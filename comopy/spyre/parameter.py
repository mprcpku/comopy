# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Module parameter and local parameter.

ModuleParam and LocalParam correspond to module parameters and local parameters
in SystemVerilog, respectively. These enable parameterized hardware designs.
"""

from __future__ import annotations

from typing import Any

from comopy.bitvals import Bits, ParamConst

from .circuit_object import CircuitObject


class ModuleParam(ParamConst):
    """Module parameter for hardware designs."""

    def __init__(self, value: Any, name: str = "") -> None:
        if not isinstance(value, (int, Bits)):
            raise TypeError(
                f"Invalid value type '{type(value).__name__}' for ModuleParam."
            )
        super().__init__(value, name, overridable=True)

    def instantiate(self, value: Any) -> ModuleParam:
        """Instantiate the module parameter with a new value."""
        self.__check_param_type(value)

        # Literal value
        if isinstance(value, (int, Bits)):
            return ModuleParam(value, self.param_name)

        # Assign from a named parameter or expression.
        assert isinstance(value, ParamConst)
        new = ModuleParam(value.param_value, self.param_name)
        new._op = ParamConst.Op.ASSIGN
        new._left = value
        new._right = None
        return new

    def __check_param_type(self, value: Any) -> None:
        name = self.param_name
        if isinstance(value, ParamConst):
            value = value.param_value

        # Integer parameter
        if isinstance(self.param_value, int):
            if isinstance(value, int):
                return
            raise ValueError(
                f"Invalid value type for parameter '{name}', expected int."
            )

        # Bits parameter
        assert isinstance(self.param_value, Bits)
        nbits = self.param_value.nbits
        if not isinstance(value, Bits):
            raise ValueError(
                f"Invalid value type for parameter '{name}', "
                f"expected Bits{nbits}."
            )
        if value.is_parameterized:
            raise ValueError(
                f"Parameter '{name}' cannot be assigned a Bits literal with "
                "a parameterized width. Use a ModuleParam reference instead."
            )
        if value.nbits != nbits:
            raise ValueError(
                f"Invalid value type for parameter '{name}', "
                f"expected Bits{nbits}."
            )


class LocalParam(ParamConst, CircuitObject):
    """Local parameter for constants within modules and packages."""

    _pkg_name: str = ""  # Package name for use_package()

    def __init__(self, value: Any) -> None:
        CircuitObject.__init__(self)

        # Handle literal constants.
        if isinstance(value, int):
            ParamConst.__init__(self, value)
            return
        if isinstance(value, Bits):
            ParamConst.__init__(self, value)
            return

        # Assign from a named parameter (LocalParam or ModuleParam).
        if isinstance(value, (LocalParam, ModuleParam)):
            assert value.param_name
            ParamConst.__init__(self, value.param_value)
            self._op = ParamConst.Op.ASSIGN
            self._left = value
            self._right = None
            return

        if isinstance(value, ParamConst):
            # Create a LocalParam from a ParamConst expression.
            assert value.is_intermediate
            if not isinstance(value.param_value, (int, Bits)):
                value_type = type(value.param_value).__name__
                raise TypeError(
                    f"Invalid value type '{value_type}' for LocalParam."
                )
            if not value.all_leaf_nodes_of(
                (int, Bits, LocalParam, ModuleParam)
            ):
                raise ValueError("LocalParam requires a constant expression.")
            ParamConst.__init__(self, value.param_value)
            self._op = value._op
            self._left = value._left
            self._right = value._right
            return

        raise TypeError(
            f"Invalid value type '{type(value).__name__}' for LocalParam."
        )

    def alias(self) -> LocalParam:
        assert isinstance(self.param_value, (int, Bits))
        new = LocalParam(self.param_value)
        new._op = ParamConst.Op.ASSIGN
        new._left = self
        new._right = None
        return new

    def clone(self) -> LocalParam:
        assert isinstance(self.param_value, (int, Bits))
        new = LocalParam(self.param_value)
        new._op = self._op
        new._left = self._left
        new._right = self._right
        return new

    @property
    def pkg_name(self) -> str:
        return self._pkg_name

    @pkg_name.setter
    def pkg_name(self, name: str) -> None:
        self._pkg_name = name

    # Assemble the parameter.
    #
    def assemble(self) -> None:
        assert self._name and self._param_name == ""
        self.param_name = self._name
