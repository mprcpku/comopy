# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
ComoPy simulator handle classes exposed to cocotb.
"""

from __future__ import annotations

from typing import Any

from .type_consts import *


class ComopySimIterator:
    """Iterator over child handles."""

    def __init__(self, children: list[ComopySimHandle]) -> None:
        self._children = iter(children)

    def __iter__(self) -> ComopySimIterator:
        return self

    def __next__(self) -> ComopySimHandle:
        return next(self._children)

    def __eq__(self, other: object) -> bool:
        return self is other

    def __ne__(self, other: object) -> bool:
        return not self.__eq__(other)

    def __hash__(self) -> int:
        return id(self)


class ComopySimHandle:
    """Base class for ComoPy module/signal handles exposed to cocotb."""

    _name: str = ""
    _type: int = UNKNOWN

    # Navigation
    #
    def get_handle_by_name(
        self,
        name: str,
        discovery_method: Any = None,
    ) -> ComopySimHandle | None:
        return None

    def get_handle_by_index(self, index: int) -> ComopySimHandle | None:
        return None

    def iterate(self, mode: int) -> ComopySimIterator:
        return ComopySimIterator([])

    def package_iterate(self) -> ComopySimIterator:
        return ComopySimIterator([])

    # Metadata
    #
    def get_name_string(self) -> str:
        return self._name

    def get_type(self) -> int:
        return self._type

    def get_type_string(self) -> str:
        return str(self._type)

    def get_const(self) -> bool:
        return False

    def get_indexable(self) -> bool:
        return False

    def get_num_elems(self) -> int:
        return 0

    def get_range(self) -> tuple[int, int, int]:
        # (left, right, direction)
        return (0, 0, RANGE_NO_DIR)

    def get_definition_name(self) -> str:
        return self._name

    def get_definition_file(self) -> str:
        return ""

    # Value read
    #
    def get_signal_val_binstr(self) -> str:
        raise NotImplementedError(
            f"Type {self.get_type_string()} does not support value reads"
        )

    def get_signal_val_long(self) -> int:
        raise NotImplementedError(
            f"Type {self.get_type_string()} does not support value reads"
        )

    def get_signal_val_real(self) -> float:
        raise NotImplementedError(
            f"Type {self.get_type_string()} does not support value reads"
        )

    def get_signal_val_str(self) -> bytes:
        raise NotImplementedError(
            f"Type {self.get_type_string()} does not support value reads"
        )

    # Value write
    #
    def set_signal_val_binstr(self, action: int, value: str) -> None:
        raise NotImplementedError(
            f"Type {self.get_type_string()} does not support value writes"
        )

    def set_signal_val_int(self, action: int, value: int) -> None:
        raise NotImplementedError(
            f"Type {self.get_type_string()} does not support value writes"
        )

    def set_signal_val_real(self, action: int, value: float) -> None:
        raise NotImplementedError(
            f"Type {self.get_type_string()} does not support value writes"
        )

    def set_signal_val_str(self, action: int, value: bytes) -> None:
        raise NotImplementedError(
            f"Type {self.get_type_string()} does not support value writes"
        )

    # Operators
    #
    def __eq__(self, other: object) -> bool:
        return self is other

    def __ne__(self, other: object) -> bool:
        return not self.__eq__(other)

    def __hash__(self) -> int:
        return id(self)
