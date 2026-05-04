# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Auxiliary IR elements for AST-to-IR translation.
"""

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Sequence

import circt.ir as IR
from circt.dialects import sv

# Suppress type checking for CIRCT classes not exported in Python.
from circt.dialects.hw import ParamIntType as hwParamIntType  # type: ignore

from .parser_defs import auto_int_localparam


# Forced CIRCT i32 for integer expressions
#
class ForcedI32Type(Enum):
    """Enumeration for forced i32 type usage."""

    FUNCTION_RET = auto()
    MODULE_PARAM = auto()
    LOCAL_PARAM = auto()
    LOOP_VAR = auto()
    CONSTANT_EXPR = auto()
    VARIABLE_EXPR = auto()  # Containing LOOP_VAR


# Local parameters for parameterized-width integer constants
#
class ParameterizedIntRegistry:
    """Registry of local parameters for parameterized-width integers."""

    _localparam_ip: IR.InsertionPoint
    _registry: dict[tuple[hwParamIntType, int], IR.Value]
    _counter: int = 0

    def __init__(self, localparam_ip: IR.InsertionPoint) -> None:
        self._localparam_ip = localparam_ip
        self._registry = {}
        self._counter = 0

    def parameterized_int(
        self, int_type: hwParamIntType, value: int
    ) -> IR.Value:
        """Get or create a sv.localparam for a parameterized-width integer."""
        assert isinstance(int_type, hwParamIntType) and isinstance(value, int)
        key = (int_type, value)
        if key in self._registry:
            return self._registry[key]

        # Create a new local parameter
        name = auto_int_localparam(self._counter)
        self._counter += 1
        with self._localparam_ip:
            i32_type = IR.IntegerType.get_signed(32)
            value_attr = IR.IntegerAttr.get(i32_type, value)
            ir_result = sv.localparam(value_attr, name, results=[int_type])
            assert isinstance(ir_result, IR.Value)
            self._registry[key] = ir_result
        return ir_result


# Bits
#
@dataclass(frozen=True)
class SignedValue:
    """A signed IR.Value, as returned by Bits.S."""

    bits_ir: IR.Value


@dataclass(frozen=True)
class BitsMethod:
    """A bound Bits method with associated IR.Value and method name."""

    method_name: str
    bits_ir: SignedValue | IR.Value


# Concatenation
#
class ConcatLHS:
    """A concatenation for left-hand side usage.

    CIRCT IR does not directly support left-hand side concatenation
    assignments, requiring conversion to assignments of individual parts.
    ConcatLHS records the composition when parsing left-hand side
    concatenations.
    """

    _parts: list[tuple[Any, int]]
    _width: int
    _rvalue: IR.Value | None

    def __init__(self, parts: Sequence[Any]) -> None:
        # Import here to avoid circular dependency
        from .circt_ir import ir_is_result_of, ir_width

        # The RHS value faking the LHS concatenation expression
        self._rvalue = None

        # Store (part, width) tuples in the part list
        self._parts = []
        self._width = 0
        for part in parts:
            if isinstance(part, (sv.LogicOp, sv.RegOp)):
                part_width = ir_width(part)
            elif isinstance(part, IR.OpResult):
                assert ir_is_result_of(
                    part,
                    "sv.indexed_part_select_inout",
                    "sv.struct_field_inout",
                )
                part_width = ir_width(part)
            elif isinstance(part, ConcatLHS):
                part_width = part.width
            else:
                raise TypeError(
                    f"Unsupported part type '{type(part).__name__}'."
                )
            self._parts.append((part, part_width))
            self._width += part_width

    @property
    def width(self) -> int:
        return self._width

    @property
    def parts(self) -> list[tuple[Any, int]]:
        return self._parts

    @property
    def rvalue(self) -> IR.Value:
        assert self._rvalue
        return self._rvalue

    @rvalue.setter
    def rvalue(self, value: IR.Value) -> None:
        assert isinstance(value, IR.Value)
        self._rvalue = value


# For statement
#
@dataclass(frozen=True)
class LoopVar:
    """An induction variable in a for loop."""

    name: str
    var: IR.BlockArgument


@dataclass(frozen=True)
class LoopRange:
    """A loop range with start, stop, step values."""

    start_ir: IR.Value
    stop_ir: IR.Value
    step_ir: IR.Value


# Match statement
#
@dataclass
class CaseDefault:
    """A default case in a match statement."""

    explicit_empty: bool = False  # True if body explicitly uses 'pass'
