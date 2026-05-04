# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
CIRCT parameter utilities.
"""

from typing import Any

import circt.ir as IR
from circt.dialects import hw, sv

# Suppress type checking for CIRCT classes not exported in Python.
from circt.dialects.hw import ParamDeclAttr as hwParamDeclAttr  # type: ignore
from circt.dialects.hw import (
    ParamDeclRefAttr as hwParamDeclRefAttr,  # type: ignore
)
from circt.dialects.hw import ParamIntType as hwParamIntType  # type: ignore

from comopy.bitvals import Bits, ParamConst
from comopy.spyre import ModuleParam

from .aux_ir import ConcatLHS


# Internal helper functions
#
def _ir_integer_type(width: int) -> IR.IntegerType:
    assert isinstance(width, int) and width > 0
    return IR.IntegerType.get_signless(width)


def _ir_si32_type() -> IR.IntegerType:
    return IR.IntegerType.get_signed(32)


def _ir_param_type(param: ParamConst) -> IR.Type:
    assert isinstance(param, ParamConst)
    value = param.param_value

    if isinstance(value, int):
        return _ir_si32_type()
    else:
        assert isinstance(value, Bits)
        if value.is_parameterized:
            return ir_param_int_type(value.width_param)
        else:
            return _ir_integer_type(value.nbits)


# IR attributes
#
# Declare module parameters using #hw.param.decl and local parameters
# using sv.localparam.
def ir_param_decl_attr(param: ModuleParam) -> IR.Attribute:
    """Create an IR parameter declaration attribute from a module parameter."""
    assert isinstance(param, ModuleParam) and param.param_name
    param_name = param.param_name

    # Get the parameter type.
    param_type = _ir_param_type(param)

    # Create declaration for integer parameters.
    if isinstance(param_type, IR.IntegerType):
        value = int(param.param_value)
        value_attr = IR.IntegerAttr.get(param_type, value)
        decl_attr = hwParamDeclAttr.get(param_name, param_type, value_attr)
        assert isinstance(decl_attr, IR.Attribute)
        return decl_attr

    # Create declaration for parameterized integer parameters.
    decl_attr = hwParamDeclAttr.get_nodefault(param_name, param_type)
    assert isinstance(decl_attr, IR.Attribute)
    return decl_attr


# CIRCT does not allow local parameters in parameter value expressions
# (#hw.param.expr), because they are SSA values rather than attributes and
# cannot be type-checked.
# However, LocalParam is permitted here to allow referencing local parameters
# in parameterized width/size expressions, which CIRCT does not type-check.
def ir_param_ref_attr(param: ParamConst) -> IR.Attribute:
    """Create an IR parameter reference attribute for a named ParamConst."""
    assert isinstance(param, ParamConst) and param.param_name

    # Get the parameter type.
    param_type = _ir_param_type(param)

    # Parse the parameter reference assembly to an IR attribute.
    ref_asm = f'#hw.param.decl.ref<"{param.param_name}"> : {param_type}'
    ref_attr = hwParamDeclRefAttr.parse(ref_asm, IR.Context.current)
    assert isinstance(ref_attr, IR.Attribute)
    return ref_attr


def ir_param_expr_attr(param_expr: ParamConst) -> IR.Attribute:
    """Create an IR parameter expression attribute."""
    assert isinstance(param_expr, ParamConst) and param_expr.is_expr

    # Expression type
    if isinstance(param_expr.param_value, int):
        expr_type = _ir_si32_type()
    else:
        assert isinstance(param_expr.param_value, Bits)
        if param_expr.param_value.is_parameterized:
            assert False, "NOT IMPLEMENTED"
        expr_type = _ir_integer_type(param_expr.param_value.nbits)
    assert isinstance(expr_type, IR.IntegerType)

    # Expression assembly
    expr_asm = _ir_param_expr_asm(param_expr)

    # Parse the expression assembly to an IR attribute.
    assert isinstance(expr_asm, str)
    assert expr_asm.startswith("#hw.param.") and expr_asm[-1] == ">"
    expr_attr_asm = f"{expr_asm} : {expr_type}"
    expr_attr = IR.Attribute.parse(expr_attr_asm, IR.Context.current)
    assert isinstance(expr_attr, IR.Attribute)
    return expr_attr


def _ir_param_expr_asm(param_expr: ParamConst) -> str:
    assert isinstance(param_expr, ParamConst) and param_expr.is_expr
    match param_expr.op:
        case ParamConst.Op.ASSIGN:
            # Used in localparam definition and module parameter instantiation.
            assert isinstance(param_expr.left, ModuleParam)
            assert param_expr.right is None
            return _ir_param_asm_operand(param_expr.left)
        case ParamConst.Op.ADD:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.add<{left}, {right}>"
        case ParamConst.Op.SUB:
            # Sub is not supported as a ParamExprAttr.
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            right_neg = f"#hw.param.expr.mul<{right}, -1>"
            return f"#hw.param.expr.add<{left}, {right_neg}>"
        case ParamConst.Op.MUL:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.mul<{left}, {right}>"
        case ParamConst.Op.DIVU:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.divu<{left}, {right}>"
        case ParamConst.Op.MODU:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.modu<{left}, {right}>"
        case ParamConst.Op.AND:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.and<{left}, {right}>"
        case ParamConst.Op.OR:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.or<{left}, {right}>"
        case ParamConst.Op.XOR:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.xor<{left}, {right}>"
        case ParamConst.Op.SHL:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.shl<{left}, {right}>"
        case ParamConst.Op.SHRS:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.shrs<{left}, {right}>"
        case ParamConst.Op.SHRU:
            left = _ir_param_asm_operand(param_expr.left)
            right = _ir_param_asm_operand(param_expr.right)
            return f"#hw.param.expr.shru<{left}, {right}>"
        case ParamConst.Op.CLOG2:
            assert isinstance(param_expr.left, ParamConst)
            assert param_expr.right is None
            operand = _ir_param_asm_operand(param_expr.left)
            return f"#hw.param.expr.clog2<{operand}>"
        case _:
            assert False, "NOT IMPLEMENTED"


def _ir_param_asm_operand(operand: ParamConst | Any) -> str:
    # Integer literal
    if isinstance(operand, int):
        return str(operand)

    # Bits literal
    if isinstance(operand, Bits):
        assert False, "NOT IMPLEMENTED"

    # Parameter constant
    assert isinstance(operand, ParamConst)
    return ir_param_asm_no_type(operand)


def ir_param_asm_no_type(param: ParamConst) -> str:
    """Generate assembly for a parameter constant (without type annotation)."""
    assert isinstance(param, ParamConst)

    # Parameter reference
    if param.param_name:
        return f'#hw.param.decl.ref<"{param.param_name}">'

    # Parameter expression
    assert param.is_expr
    return _ir_param_expr_asm(param)


# IR types
#
def ir_param_int_type(width_param: ParamConst) -> IR.Type:
    """Create an IR parameterized integer type."""
    assert isinstance(width_param, ParamConst)
    assert isinstance(width_param.param_value, int)

    # Create attribute for the width parameter.
    if width_param.param_name:
        width_param_attr = ir_param_ref_attr(width_param)
    else:
        assert width_param.is_expr
        width_param_attr = ir_param_expr_attr(width_param)

    # Create parameterized integer type.
    ctx = IR.Context.current
    param_int_type = hwParamIntType.get_from_param(ctx, width_param_attr)
    assert isinstance(param_int_type, IR.Type)
    return param_int_type


def ir_is_param_int_type(ir_type: IR.Type | ConcatLHS) -> bool:
    """Check if an IR type is a parameterized integer type."""
    if isinstance(ir_type, ConcatLHS):
        return False
    assert isinstance(ir_type, IR.Type)
    if isinstance(ir_type, hwParamIntType):
        return True
    return hwParamIntType.isinstance(ir_type)


def ir_specialize_param_int_type(
    ir_type: IR.Type, param_values: dict[str, IR.Attribute]
) -> IR.IntegerType | hwParamIntType:
    """Specialize a parameterized type with concrete parameter values."""
    assert isinstance(ir_type, IR.Type)
    if hwParamIntType.isinstance(ir_type):
        ir_type = hwParamIntType(ir_type)
    assert isinstance(ir_type, hwParamIntType)

    # Evaluate the parameterized width.
    width_attr = ir_type.width  # type: ignore
    width_asm, type_asm = _split_attr_asm(width_attr)
    result = _eval_param_asm(width_asm, param_values)
    if isinstance(result, int):
        return _ir_integer_type(result)

    # Parse the result assembly to an IR attribute.
    assert isinstance(result, str)
    assert result.startswith("#hw.param.") and result[-1] == ">"
    result_attr_asm = f"{result} : {type_asm}"
    result_attr = IR.Attribute.parse(result_attr_asm, IR.Context.current)
    assert isinstance(result_attr, IR.Attribute)

    # Return the specialized type.
    ctx = IR.Context.current
    param_int_type = hwParamIntType.get_from_param(ctx, result_attr)
    assert isinstance(param_int_type, IR.Type)
    return param_int_type


def _split_attr_asm(attr: IR.Attribute) -> tuple[str, str]:
    assert isinstance(attr, IR.Attribute)
    attr_asm = str(attr)
    colon = attr_asm.rfind(" : ")
    assert colon > 0
    return attr_asm[:colon], attr_asm[colon + 3 :]


def _eval_param_asm(
    param_asm: str, param_values: dict[str, IR.Attribute]
) -> int | str:
    param_asm = param_asm.strip()

    # Parameter reference
    if param_asm.startswith('#hw.param.decl.ref<"'):
        assert param_asm[-1] == ">"
        start = len('#hw.param.decl.ref<"')
        stop = param_asm.index('">', start)
        name = param_asm[start:stop]
        assert name in param_values
        value_attr = param_values[name]
        if isinstance(value_attr, IR.IntegerAttr):
            return value_attr.value
        value_operand, _ = _split_attr_asm(value_attr)
        assert value_operand.startswith("#hw.param.")
        return value_operand

    # Parameter expression
    if param_asm.startswith("#hw.param.expr."):
        assert param_asm[-1] == ">"
        start = len("#hw.param.expr.")
        stop = param_asm.index("<", start)
        op = param_asm[start:stop]
        operands = _split_param_operands(param_asm[stop + 1 : -1])
        values = [_eval_param_asm(x, param_values) for x in operands]

        # Unary operators
        if op == "clog2":
            assert len(values) == 1
            if isinstance(values[0], int):
                n = values[0]
                assert n >= 1
                return (n - 1).bit_length()
            else:
                return f"#hw.param.expr.clog2<{values[0]}>"

        # Binary operators
        assert len(values) == 2
        if isinstance(values[0], int) and isinstance(values[1], int):
            match op:
                case "add":
                    return values[0] + values[1]
                # No #hw.param.expr.sub in CIRCT.
                case "mul":
                    return values[0] * values[1]
                case "divu":
                    return values[0] // values[1]
                case "modu":
                    return values[0] % values[1]
                case "and":
                    return values[0] & values[1]
                case "or":
                    return values[0] | values[1]
                case "xor":
                    return values[0] ^ values[1]
                case "shl":
                    return values[0] << values[1]
                case "shrs":
                    return values[0] >> values[1]
                case "shru":
                    return values[0] >> values[1]
                case _:
                    assert False, "NOT IMPLEMENTED"
        else:
            match op:
                case "add":
                    return f"#hw.param.expr.add<{values[0]}, {values[1]}>"
                # No #hw.param.expr.sub in CIRCT.
                case "mul":
                    return f"#hw.param.expr.mul<{values[0]}, {values[1]}>"
                case "divu":
                    return f"#hw.param.expr.divu<{values[0]}, {values[1]}>"
                case "modu":
                    return f"#hw.param.expr.modu<{values[0]}, {values[1]}>"
                case "and":
                    return f"#hw.param.expr.and<{values[0]}, {values[1]}>"
                case "or":
                    return f"#hw.param.expr.or<{values[0]}, {values[1]}>"
                case "xor":
                    return f"#hw.param.expr.xor<{values[0]}, {values[1]}>"
                case "shl":
                    return f"#hw.param.expr.shl<{values[0]}, {values[1]}>"
                case "shrs":
                    return f"#hw.param.expr.shrs<{values[0]}, {values[1]}>"
                case "shru":
                    return f"#hw.param.expr.shru<{values[0]}, {values[1]}>"
                case _:
                    assert False, "NOT IMPLEMENTED"

    return int(param_asm)


def _split_param_operands(s: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    start = 0
    for i, ch in enumerate(s):
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(s[start:i])
            start = i + 1
    if start < len(s):
        parts.append(s[start:])
    return parts


# IR values
#
def ir_coerce_param_int_value(
    value: IR.Value, value_type: IR.Type
) -> IR.Value:
    """Coerce a parameterized width value to !hw.int<... : si32> type."""
    assert isinstance(value, IR.Value)
    assert hwParamIntType.isinstance(value_type)
    value_type = hwParamIntType(value_type)

    # Check width parameter signedness.
    width_attr = value_type.width  # type: ignore
    assert isinstance(width_attr, IR.Attribute)
    width_type = width_attr.type
    assert isinstance(width_type, IR.IntegerType)
    if width_type.is_signed:
        return value

    # CIRCT uses unsigned width (i32) for !hw.int by default, but Verilog
    # semantics require signed width (si32).
    # Use sv.verbatim_expr() to perform type coercion.
    attr_value, attr_type = _split_attr_asm(width_attr)
    assert attr_type == "i32"
    signed_attr_asm = f"{attr_value} : si32"
    ctx = IR.Context.current
    signed_attr = IR.Attribute.parse(signed_attr_asm, ctx)
    assert isinstance(signed_attr, IR.Attribute)
    fixed_value_type = hwParamIntType.get_from_param(ctx, signed_attr)
    fixed_value = sv.verbatim_expr(fixed_value_type, "{{0}}", [value])
    assert isinstance(fixed_value, IR.Value)
    return fixed_value


# IR operations
#
def ir_param_value_op(param: ModuleParam) -> IR.Value:
    """Read a module parameter using a Verilog verbatim expression."""
    assert isinstance(param, ModuleParam)

    # Get the parameter type.
    param_type = _ir_param_type(param)

    # CIRCT IR operations require unsigned operands.
    # Convert signed parameters to unsigned types.
    if isinstance(param_type, IR.IntegerType) and param_type.is_signed:
        param_type = _ir_integer_type(param_type.width)

    # Work around !hw.int not supporting signed width using sv.verbatim_expr():
    # - In CIRCT IR, !hw.int type requires unsigned width.
    # - Parameter expression canonicalization requires `- N` as `+ N * -1`, but
    #   unsigned types parse -1 as unsigned.
    # - Conversely, Verilog's unsized literals are signed by default, requiring
    #   signed width parameter types.
    # - While ir_param_int_type() supports signed width parameters in !hw.int,
    #   hw.param_value() loses signedness information, causing a type mismatch.
    # - Therefore, use sv.verbatim_expr() instead of hw.param_value().
    ir_result = sv.verbatim_expr(param_type, param.param_name, [])
    assert isinstance(ir_result, IR.Value)
    return ir_result
