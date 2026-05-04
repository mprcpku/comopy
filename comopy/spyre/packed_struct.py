# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Packed structure for undirected signal grouping.

PackedStruct enables hierarchical organization of signals without direction
constraints, corresponding to SystemVerilog packed struct types.
"""

from __future__ import annotations

from .circuit_object import CircuitObject, IODirection
from .connectable import Connectable
from .signal import Signal


class StructView:
    """Read-only integer view of a PackedStruct with named field access.

    StructView interprets an integer value according to a PackedStruct class
    definition, enabling extraction of individual fields by name.

    Can be created in two modes:
    - From integer: StructView(PackedStruct, 0x1_AB_CD)
    - From fields: StructView(PackedStruct, a=0xAB, b=0xCD)
    """

    _MISSING = object()  # Sentinel for mode detection

    def __init__(
        self,
        struct_cls: type[PackedStruct],
        _value: int | str | object = _MISSING,
        **kwargs,
    ) -> None:
        if _value is not self._MISSING and kwargs:
            cls_name = struct_cls.__name__
            raise TypeError(
                f"{cls_name}.view() cannot mix positional value "
                "and field kwargs."
            )

        self._cls = struct_cls
        self._layout = self._compute_layout(struct_cls)

        if _value is not self._MISSING:
            # from integer
            assert isinstance(_value, (int, str))
            self._value = int(_value)
        else:
            # from fields, pack them into integer
            self._value = self._pack_fields(kwargs)

    @staticmethod
    def _compute_layout(struct_cls: type[PackedStruct]) -> dict[str, tuple]:
        # Scan class attributes to extract fields.
        field_names = []
        for name, obj in vars(struct_cls).items():
            if not isinstance(obj, Signal):
                continue
            if hasattr(PackedStruct, name):
                continue
            field_names.append(name)

        # Compute offsets from LSB (right to left).
        layout = {}
        offset = 0
        for name in reversed(field_names):
            obj = getattr(struct_cls, name)
            nbits = obj.nbits

            # Check for nested structures.
            if isinstance(obj, PackedStruct):
                assert False, "UNIMPLEMENTED"

            layout[name] = (offset, nbits, None)
            offset += nbits

        return layout

    def _pack_fields(self, field_values: dict) -> int:
        value = 0
        for name, field_val in field_values.items():
            if name not in self._layout:
                cls_name = self._cls.__name__
                raise AttributeError(f"'{cls_name}' has no field '{name}'.")
            offset, width, _ = self._layout[name]
            mask = (1 << width) - 1
            value |= (field_val & mask) << offset
        return value

    def __getattr__(self, name: str) -> int | StructView:
        if name not in self._layout:
            cls_name = self._cls.__name__
            raise AttributeError(f"'{cls_name}' has no field '{name}'.")

        offset, width, nested_cls = self._layout[name]
        mask = (1 << width) - 1
        field_value = (self._value >> offset) & mask

        if nested_cls is not None:
            assert False, "UNIMPLEMENTED"

        return field_value

    def __int__(self) -> int:
        return self._value


class PackedStruct(Signal):
    """Packed structure for undirected signal grouping.

    PackedStruct creates and assembles its instance members from circuit
    objects declared as class attributes, which serve as templates.
    Subclass PackedStruct to define reusable structure types with hierarchical
    signal organization.
    """

    _field_names: list[str]
    _fields: list[CircuitObject]  # assembled fields

    # Initialization
    #
    def __init__(self, link: Connectable | None = None) -> None:
        cls = self.__class__
        width = 0
        self._field_names = []
        for name, obj in vars(cls).items():
            if not isinstance(obj, Signal):
                continue
            if hasattr(PackedStruct, name):
                raise ValueError(
                    f"Cannot overwrite attribute '{name}' of PackedStruct."
                )
            if obj.direction is not None:
                raise ValueError(
                    f"Directed signal '{name}' in "
                    f"packed structure '{cls.__name__}'."
                    "\n- Use IOStruct to organize directed I/O ports."
                )
            assert not obj.is_parameterized
            width += obj.nbits
            self._field_names.append(name)
        if width == 0:
            raise ValueError(f"Empty packed structure '{cls.__name__}'.")
        super().__init__(width, link)
        self._fields = []

    # Ensure 'flipped' is a keyword-only argument to prevent misuse as 'link'.
    def create(
        self, link: Connectable | None = None, *, flipped: bool = False
    ) -> PackedStruct:
        """Create a new instance of the same type."""
        assert not self.is_parameterized
        new = self.__class__(link)
        assert new._nbits == self._nbits
        if self.direction is not None:
            if flipped:
                new._direction = self.direction.flip()
            else:
                new._direction = self.direction
        return new

    # Properties
    #
    @property
    def all_fields(self) -> list[CircuitObject]:
        assert self.assembled
        return self._fields

    # Data view
    #
    @classmethod
    def view(cls, _value=StructView._MISSING, **kwargs) -> StructView:
        """Create a StructView of this structure from an integer or fields."""
        return StructView(cls, _value, **kwargs)

    # Assembling
    #
    def assemble(self) -> None:
        """Create and initialize all fields in the packed structure."""
        stop = self._nbits
        for name in self._field_names:
            obj = getattr(self.__class__, name)
            assert isinstance(obj, Signal)
            nbits = obj.nbits
            field = obj.create(self[stop - nbits : stop])  # link to data slice
            setattr(self, name, field)  # assemble signal for the field
            self._fields.append(field)
            stop -= nbits
        assert stop == 0
