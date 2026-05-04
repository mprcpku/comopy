# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Parameter constants for hardware parameterization.

The ParamConst class represents a named constant used in parameterized designs.
It maintains the constant's value and an expression tree that defines it.
"""

from __future__ import annotations

from enum import Enum, auto
from typing import TYPE_CHECKING, Any, Callable, NoReturn

from .bits_data import BitsData

if TYPE_CHECKING:
    from comopy.spyre.signal_bundle import SignalBundle

    from .bits import Bits, Bits1, SignedBits  # pragma: no cover


class _ParamConstIterator:
    """Iterator for pre-order traversal of ParamConst expression tree."""

    def __init__(self, root: ParamConst) -> None:
        assert isinstance(root, ParamConst)
        self.stack = [root]

    def __iter__(self) -> _ParamConstIterator:
        return self

    def __next__(self) -> ParamConst | Any:
        if not self.stack:
            raise StopIteration

        node = self.stack.pop()
        if isinstance(node, ParamConst):
            if node.right:
                self.stack.append(node.right)
            if node.left:
                self.stack.append(node.left)
        return node


class ParamConst:
    """A parameter constant with an expression tree."""

    # Operators
    class Op(Enum):
        NOP = auto()
        ASSIGN = auto()
        NEG = auto()
        INV = auto()
        ADD = auto()
        SUB = auto()
        MUL = auto()
        DIVU = auto()  # Integer division (positive only)
        MODU = auto()  # Integer modulus (positive only)
        AND = auto()
        OR = auto()
        XOR = auto()
        SHL = auto()
        SHRS = auto()
        SHRU = auto()
        CLOG2 = auto()

    # Parameter definition
    _param_name: str  # Avoid conflicts with CircuitObject._name
    _param_value: Any
    _overridable: bool  # Whether this parameter can be overridden

    # Expression tree
    _op: ParamConst.Op
    _left: ParamConst | Any  # ParamConst, literal value, or None
    _right: ParamConst | Any  # ParamConst, literal value, or None

    def __init__(
        self, value: Any, name: str = "", overridable: bool = False
    ) -> None:
        if isinstance(value, ParamConst):
            raise TypeError(
                "Cannot initialize a ParamConst with another ParamConst."
                "\n- Use alias() to create an alias of an existing ParamConst."
            )

        self._param_name = name
        self._param_value = value
        self._overridable = overridable
        self._op = ParamConst.Op.NOP
        self._left = None
        self._right = None

    def alias(self) -> ParamConst:
        new = ParamConst(self.param_value, self.param_name, self._overridable)
        new._op = ParamConst.Op.ASSIGN
        new._left = self
        new._right = None
        return new

    # Properties
    #
    @property
    def param_name(self) -> str:
        return self._param_name

    @param_name.setter
    def param_name(self, name: str) -> None:
        self._param_name = name

    @property
    def param_value(self) -> Any:
        return self._param_value

    @property
    def overridable(self) -> bool:
        return self._overridable

    @property
    def op(self) -> ParamConst.Op:
        return self._op

    @property
    def left(self) -> ParamConst | Any:
        return self._left

    @property
    def right(self) -> ParamConst | Any:
        return self._right

    @property
    def is_expr(self) -> bool:
        return self._op != ParamConst.Op.NOP

    @property
    def is_literal(self) -> bool:
        return self._param_name == "" and not self.is_expr

    @property
    def is_intermediate(self) -> bool:
        return self._param_name == "" and self.is_expr

    # SPYRE interfaces
    #
    @property
    def S(self) -> int | SignedBits:
        if isinstance(self._param_value, int):
            return self._param_value
        if isinstance(self._param_value, BitsData):
            return self._param_value.S
        raise TypeError(
            "Cannot get signed view of ParamConst with "
            f"value of type '{type(self._param_value).__name__}'."
        )

    def W(self) -> int:
        assert False, "UNIMPLEMENTED"

    def N(self) -> int:
        assert False, "UNIMPLEMENTED"

    def AO(self) -> Bits1:
        assert False, "UNIMPLEMENTED"

    def NZ(self) -> Bits1:
        assert False, "UNIMPLEMENTED"

    def P(self) -> Bits1:
        assert False, "UNIMPLEMENTED"

    def Z(self) -> Bits1:
        assert False, "UNIMPLEMENTED"

    def ext(self, nbits: int) -> Bits:
        assert False, "UNIMPLEMENTED"

    # Type conversions
    #
    def __int__(self) -> int:
        if isinstance(self._param_value, int):
            return self._param_value
        if hasattr(self._param_value, "__int__"):
            return self._param_value.__int__()
        raise TypeError(
            f"Cannot convert '{type(self._param_value).__name__}' to int."
        )

    def __index__(self) -> int:
        if isinstance(self._param_value, int):
            return self._param_value
        if hasattr(self._param_value, "__index__"):
            return self._param_value.__index__()
        raise TypeError(
            f"Cannot convert '{type(self._param_value).__name__}' to an index."
        )

    # Arithmetic operations
    #
    def __pos__(self) -> ParamConst:
        return self

    def __neg__(self) -> ParamConst:
        return self.__unary_op(lambda x: -x, ParamConst.Op.NEG)

    def __add__(self, other: Any) -> ParamConst:
        return self.__binary_op(other, lambda x, y: x + y, ParamConst.Op.ADD)

    def __radd__(self, other: Any) -> ParamConst:
        return self.__binary_op(
            other, lambda x, y: y + x, ParamConst.Op.ADD, reverse=True
        )

    def __sub__(self, other: Any) -> ParamConst:
        return self.__binary_op(other, lambda x, y: x - y, ParamConst.Op.SUB)

    def __rsub__(self, other: Any) -> ParamConst:
        return self.__binary_op(
            other, lambda x, y: y - x, ParamConst.Op.SUB, reverse=True
        )

    def __mul__(self, other: Any) -> ParamConst:
        return self.__binary_op(other, lambda x, y: x * y, ParamConst.Op.MUL)

    def __rmul__(self, other: Any) -> ParamConst:
        return self.__binary_op(
            other, lambda x, y: y * x, ParamConst.Op.MUL, reverse=True
        )

    def __floordiv__(self, other: Any) -> ParamConst:
        return self.__unsigned_binary_op(
            other, lambda x, y: x // y, ParamConst.Op.DIVU, "//"
        )

    def __rfloordiv__(self, other: Any) -> ParamConst:
        return self.__unsigned_binary_op(
            other, lambda x, y: y // x, ParamConst.Op.DIVU, "//", reverse=True
        )

    def __mod__(self, other: Any) -> ParamConst:
        return self.__unsigned_binary_op(
            other, lambda x, y: x % y, ParamConst.Op.MODU, "%"
        )

    def __rmod__(self, other: Any) -> ParamConst:
        return self.__unsigned_binary_op(
            other, lambda x, y: y % x, ParamConst.Op.MODU, "%", reverse=True
        )

    # Bitwise operations
    #
    def __invert__(self) -> ParamConst:
        return self.__unary_op(lambda x: ~x, ParamConst.Op.INV)

    def __and__(self, other: Any) -> ParamConst:
        return self.__binary_op(other, lambda x, y: x & y, ParamConst.Op.AND)

    def __rand__(self, other: Any) -> ParamConst:
        return self.__binary_op(
            other, lambda x, y: y & x, ParamConst.Op.AND, reverse=True
        )

    def __or__(self, other: Any) -> ParamConst:
        return self.__binary_op(other, lambda x, y: x | y, ParamConst.Op.OR)

    def __ror__(self, other: Any) -> ParamConst:
        return self.__binary_op(
            other, lambda x, y: y | x, ParamConst.Op.OR, reverse=True
        )

    def __xor__(self, other: Any) -> ParamConst:
        return self.__binary_op(other, lambda x, y: x ^ y, ParamConst.Op.XOR)

    def __rxor__(self, other: Any) -> ParamConst:
        return self.__binary_op(
            other, lambda x, y: y ^ x, ParamConst.Op.XOR, reverse=True
        )

    def __unary_op(self, func: Callable, op: ParamConst.Op) -> ParamConst:
        result = ParamConst(func(self.param_value), "", self._overridable)
        result._op = op
        result._left = self
        result._right = None
        return result

    def __binary_op(
        self,
        other: Any,
        func: Callable,
        op: ParamConst.Op,
        reverse: bool = False,
    ) -> ParamConst:
        # Create a new ParamConst for the result.
        value = other.param_value if isinstance(other, ParamConst) else other
        overridable = self._overridable
        if isinstance(other, ParamConst):
            overridable = overridable or other._overridable
        result = ParamConst(func(self.param_value, value), "", overridable)

        # Set expression tree nodes.
        result._op = op
        if reverse:
            result._left = other
            result._right = self
        else:
            result._left = self
            result._right = other
        return result

    def __unsigned_binary_op(
        self,
        other: Any,
        func: Callable,
        op: ParamConst.Op,
        op_name: str,
        reverse: bool = False,
    ) -> ParamConst:
        self_value = self.param_value
        if isinstance(other, ParamConst):
            other_value = other.param_value
        else:
            other_value = other
        if isinstance(self_value, int) and self_value < 0:
            raise ValueError(
                f"Negative integer is not supported for ParamConst {op_name}."
            )
        if isinstance(other_value, int) and other_value < 0:
            raise ValueError(
                f"Negative integer is not supported for ParamConst {op_name}."
            )
        return self.__binary_op(other, func, op, reverse)

    # Shift operations
    #
    def __lshift__(self, other: Any) -> ParamConst:
        return self.__binary_op(other, lambda x, y: x << y, ParamConst.Op.SHL)

    def __rlshift__(self, other: Any) -> ParamConst:
        return self.__binary_op(
            other, lambda x, y: y << x, ParamConst.Op.SHL, reverse=True
        )

    def __rshift__(self, other: Any) -> ParamConst:
        value = self.param_value
        op = ParamConst.Op.SHRU
        # Overridable parameters may become negative at instantiation.
        if isinstance(value, int) and (value < 0 or self._overridable):
            op = ParamConst.Op.SHRS
        elif isinstance(value, BitsData) and value.is_signed:
            op = ParamConst.Op.SHRS
        return self.__binary_op(other, lambda x, y: x >> y, op)

    def __rrshift__(self, other: Any) -> ParamConst:
        op = ParamConst.Op.SHRU
        if isinstance(other, int) and other < 0:
            op = ParamConst.Op.SHRS
        elif isinstance(other, BitsData) and other.is_signed:
            op = ParamConst.Op.SHRS
        return self.__binary_op(other, lambda x, y: y >> x, op, reverse=True)

    # Comparison operations
    # Support (ParamConst __op__ ParamConst|Any).
    #
    def __eq__(self, other: Any) -> Any:
        return self.__compare(other, lambda x, y: x == y)

    def __ne__(self, other: Any) -> Any:
        return self.__compare(other, lambda x, y: x != y)

    def __lt__(self, other: Any) -> Any:
        return self.__compare(other, lambda x, y: x < y)

    def __le__(self, other: Any) -> Any:
        return self.__compare(other, lambda x, y: x <= y)

    def __gt__(self, other: Any) -> Any:
        return self.__compare(other, lambda x, y: x > y)

    def __ge__(self, other: Any) -> Any:
        return self.__compare(other, lambda x, y: x >= y)

    def __compare(self, other: Any, op: Callable) -> Any:
        value = self._param_value
        if isinstance(other, ParamConst):
            other = other._param_value
        return op(value, other)

    # Replication
    # Keep the return type as Bits.__pow__().
    def __pow__(self, count: int) -> SignalBundle:
        raise TypeError("Cannot replicate a ParamConst.")

    # Assignments
    # Disable all in-place assignment operations.
    #
    def __iadd__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __isub__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __imul__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __imatmul__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __itruediv__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __ifloordiv__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __imod__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __ipow__(self, other: Any) -> NoReturn:  # type: ignore[misc]
        self.__wrong_assignment()

    def __iand__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __ior__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __ixor__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __ilshift__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __irshift__(self, other: Any) -> NoReturn:
        self.__wrong_assignment()

    def __wrong_assignment(self) -> NoReturn:
        raise TypeError("Cannot assign to a ParamConst.")

    # Iterator
    #
    def __iter__(self) -> _ParamConstIterator:
        return _ParamConstIterator(self)

    def all_leaf_nodes_of(self, allowed_types: tuple[type, ...]) -> bool:
        """Check if all leaf nodes in the expression are of allowed types."""
        from .bits import Bits

        assert allowed_types
        assert all(isinstance(t, type) for t in allowed_types)

        for node in self:
            # Root node
            if node is self:
                continue

            if isinstance(node, ParamConst):
                # Always reject unnamed ModuleParam/LocalParam.
                if type(node) is not ParamConst and node._param_name == "":
                    return False
                # Intermediate expression node
                if node.is_intermediate:
                    continue

            # Parameterized-width Bits is not allowed in a parameter
            # expression, because its width is not a fixed constant.
            # Define a ModuleParam or LocalParam for it instead.
            if isinstance(node, Bits) and node.is_parameterized:
                return False

            if not isinstance(node, allowed_types):
                return False
        return True

    # Override
    #
    def all_overridable_leaves(self) -> set[str]:
        """Get the set of all overridable leaf names in the expression tree."""
        leaves = set()
        for node in self:
            if not isinstance(node, ParamConst):
                continue
            if node._overridable and not node.is_expr:
                assert node.param_name
                leaves.add(node.param_name)
        return leaves

    def evaluate_with(self, leaf_values: dict[str, Any]) -> Any:
        """Evaluate the parameter expression with given leaf values."""
        # Literal
        if self.is_literal:
            assert not self.overridable
            return self._param_value

        # Leaf node (named parameter)
        if not self.is_expr:
            if self._overridable:
                # Look up the overridable parameter value.
                assert self._param_name in leaf_values
                value = leaf_values[self._param_name]
                assert isinstance(value, type(self._param_value))
                return value
            else:
                # Non-overridable parameter, use current value.
                return self._param_value

        # Expression node
        left = self._left
        if isinstance(left, ParamConst):
            left = left.evaluate_with(leaf_values)
        right = self._right
        if isinstance(right, ParamConst):
            right = right.evaluate_with(leaf_values)
        return self.__evaluate_op(left, right)

    def __evaluate_op(self, left: Any, right: Any) -> Any:
        assert self._op != ParamConst.Op.NOP
        if self._op == ParamConst.Op.ASSIGN:
            return left
        elif self._op == ParamConst.Op.NEG:
            return -left
        elif self._op == ParamConst.Op.INV:
            return ~left
        elif self._op == ParamConst.Op.ADD:
            return left + right
        elif self._op == ParamConst.Op.SUB:
            return left - right
        elif self._op == ParamConst.Op.MUL:
            return left * right
        elif self._op == ParamConst.Op.DIVU:
            return left // right
        elif self._op == ParamConst.Op.MODU:
            return left % right
        elif self._op == ParamConst.Op.AND:
            return left & right
        elif self._op == ParamConst.Op.OR:
            return left | right
        elif self._op == ParamConst.Op.XOR:
            return left ^ right
        elif self._op == ParamConst.Op.SHL:
            return left << right
        elif self._op == ParamConst.Op.SHRU:
            return left >> right
        elif self._op == ParamConst.Op.SHRS:
            return left >> right

    # Modification
    #
    def replace_operand(self, old: ParamConst, new: ParamConst) -> None:
        """Replace an operand in the expression tree with a new node."""
        assert isinstance(old, ParamConst) and isinstance(new, ParamConst)
        assert old.param_value == new.param_value
        if self._left is old:
            self._left = new
        elif isinstance(self._left, ParamConst):
            self._left.replace_operand(old, new)
        if self._right is old:
            self._right = new
        elif isinstance(self._right, ParamConst):
            self._right.replace_operand(old, new)


def clog2(param: ParamConst) -> ParamConst:
    """Calculate the ceiling of log2() as a ParamConst expression."""
    if not isinstance(param, ParamConst):
        raise TypeError(
            "clog2() argument must be an integer parameter expression."
        )
    if not isinstance(param.param_value, int):
        raise TypeError(
            "clog2() argument must be an integer parameter expression."
        )
    value = param.param_value
    if value <= 0:
        raise ValueError(
            "clog2() argument must be a positive integer parameter expression."
        )

    value_clog2 = (value - 1).bit_length()
    result = ParamConst(value_clog2, "", param.overridable)
    result._op = ParamConst.Op.CLOG2
    result._left = param
    result._right = None
    return result
