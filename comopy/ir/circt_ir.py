# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
CIRCT IR utilities.
"""

import io
from typing import Any, Sequence

import circt.ir as IR
from circt import support
from circt.dialects import comb, hw, sv

# Suppress type checking for CIRCT classes not exported in Python.
from circt.dialects.hw import InOutType as hwInOutType  # type: ignore
from circt.dialects.hw import ParamIntType as hwParamIntType  # type: ignore
from circt.dialects.hw import StructType as hwStructType  # type: ignore
from circt.dialects.hw import TypeAliasType as hwTypeAliasType  # type: ignore

from comopy.bitvals import ParamConst
from comopy.spyre import EnumBase

from .aux_ir import ConcatLHS, ParameterizedIntRegistry
from .circt_param import ir_is_param_int_type, ir_param_asm_no_type


# hw.module
#
def ir_get_module_symbols(module_ir: hw.HWModuleOp) -> dict[str, Any]:
    """Build module symbol table from the module IR."""
    assert isinstance(module_ir, hw.HWModuleOp)
    symbols = {}
    entry_block = module_ir.regions[0].blocks[0]
    for op in entry_block.operations:
        match op:
            case hw.InstanceOp():
                assert isinstance(op.instanceName, IR.StringAttr)
                symbols[op.instanceName.value] = op
            case sv.LocalParamOp():
                assert isinstance(op.name, IR.StringAttr)
                symbols[op.name.value] = op
            case sv.LogicOp():
                assert isinstance(op.name, IR.StringAttr)
                symbols[op.name.value] = op
            case sv.RegOp():
                assert isinstance(op.name, IR.StringAttr)
                symbols[op.name.value] = op
    return symbols


def ir_get_module_input(
    module_ir: hw.HWModuleOp, port_name: str
) -> IR.BlockArgument:
    """Get an input port by name from the module IR."""
    assert isinstance(module_ir, hw.HWModuleOp)
    assert isinstance(port_name, str)
    assert port_name in module_ir.input_indices
    index = module_ir.input_indices[port_name]
    entry_block = module_ir.regions[0].blocks[0]
    port = entry_block.arguments[index]
    assert isinstance(port, IR.BlockArgument)
    return port


# IR attributes
#
def ir_integer_attr(width, value) -> IR.IntegerAttr:
    """Create an IR integer attribute with the given width and value."""
    assert isinstance(width, int) and width > 0
    assert isinstance(value, int)
    attr_type = ir_integer_type(width)
    attr = IR.IntegerAttr.get(attr_type, value)
    assert isinstance(attr, IR.IntegerAttr)
    return attr


def ir_i32_attr(value: int) -> IR.IntegerAttr:
    """Create an IR unsigned 32-bit integer attribute."""
    assert isinstance(value, int) and value >= 0
    attr_type = IR.IntegerType.get_signless(32)
    attr = IR.IntegerAttr.get(attr_type, value)
    assert isinstance(attr, IR.IntegerAttr)
    return attr


def ir_si32_attr(value: int) -> IR.IntegerAttr:
    """Create an IR signed 32-bit integer attribute."""
    assert isinstance(value, int)
    attr_type = IR.IntegerType.get_signed(32)
    attr = IR.IntegerAttr.get(attr_type, value)
    assert isinstance(attr, IR.IntegerAttr)
    return attr


def ir_enum_field_name(field_attr: IR.Attribute) -> str:
    """Get the enum field name from an IR attribute."""
    assert isinstance(field_attr, IR.Attribute)
    field_asm = str(field_attr)
    assert field_asm.startswith("#hw.enum.field<") and field_asm.endswith(">")
    field_content = field_asm[len("#hw.enum.field<") : -1]
    field_name = field_content.split(",")[0].strip()
    return field_name


def ir_case_pattern_attr(pattern: str) -> IR.IntegerAttr | IR.UnitAttr:
    """Create an IR case pattern attribute from a string."""
    assert isinstance(pattern, str)

    # "default"
    if not pattern:
        return IR.UnitAttr.get()

    # '0' -> 00
    # '1' -> 01
    # '?' -> 11 (z)
    assert all(c in "01?" for c in pattern)
    attr_value = 0
    for bit in pattern:
        attr_value <<= 2
        if bit == "1":
            attr_value |= 1
        elif bit == "?":
            attr_value |= 3

    attr_width = len(pattern) * 2
    return ir_integer_attr(attr_width, attr_value)


def ir_attach_name_hint(value: IR.Value, name_hint: str) -> None:
    """Attach a sv.namehint attribute to an IR value."""
    assert isinstance(value, IR.Value)
    ir_op = value.owner
    assert ir_operation_name(ir_op)
    ir_op.attributes["sv.namehint"] = IR.StringAttr.get(name_hint)


# IR type queries
#
def ir_type_to_pytype(ir_type: IR.Type) -> IR.Type:
    """Convert an IR type to its Python-bound subclass type.

    Wraps support.type_to_pytype() with a fallback for unsupported IR types.
    """
    assert isinstance(ir_type, IR.Type)
    try:
        pytype = support.type_to_pytype(ir_type)
    except TypeError:
        if hwParamIntType.isinstance(ir_type):
            return hwParamIntType(ir_type)
        # Not supported, return the original IR type.
        return ir_type
    return pytype


def ir_resolve_type(ir_type: IR.Type) -> IR.Type:
    """Resolve a type, unwrapping hw.InOutType and hw.TypeAliasType.

    Reimplements support.get_self_or_inner() for unsupported IR types.
    """
    assert isinstance(ir_type, IR.Type)
    inner_type = ir_type_to_pytype(ir_type)
    # hw.inout<...>
    if isinstance(inner_type, hwInOutType):
        inner_type = ir_type_to_pytype(inner_type.element_type)  # type: ignore
    # hw.typealias<...>
    if isinstance(inner_type, hwTypeAliasType):
        inner_type = ir_type_to_pytype(inner_type.inner_type)  # type: ignore
    assert isinstance(inner_type, IR.Type)
    return inner_type


# Used for types in hw.bitcast, reserving hw.TypeAliasType for typedefs.
def ir_value_type(ir: Any) -> IR.Type:
    """Get the value data type, unwrapping hw.InOutType if needed."""
    value = support.get_value(ir)
    assert isinstance(value, IR.Value)
    value_type = ir_type_to_pytype(value.type)
    if isinstance(value_type, hwInOutType):
        value_type = ir_type_to_pytype(value_type.element_type)  # type: ignore
    assert isinstance(value_type, IR.Type)
    return value_type


# Used for type checking and width queries, also unwrapping hw.TypeAliasType.
def ir_inner_value_type(ir: Any) -> IR.Type:
    """Get the inner type, unwrapping hw.InOutType and hw.TypeAliasType."""
    value = support.get_value(ir)
    assert isinstance(value, IR.Value)
    return ir_resolve_type(value.type)


def ir_alias_type_name(ir: Any) -> str:
    """Get the type alias name (from typedef) of an IR element."""
    value = support.get_value(ir)
    assert isinstance(value, IR.Value)
    value_type = ir_type_to_pytype(value.type)
    if isinstance(value_type, hwInOutType):
        value_type = ir_type_to_pytype(value_type.element_type)  # type: ignore
    assert isinstance(value_type, hwTypeAliasType)  # for typedef
    name = value_type.name  # type: ignore
    assert isinstance(name, str)
    return name


# IR types
#
def ir_integer_type(width: int) -> IR.IntegerType:
    """Create an IR integer type with the given width."""
    assert isinstance(width, int) and width > 0
    int_type = IR.IntegerType.get_signless(width)
    assert isinstance(int_type, IR.IntegerType)
    return int_type


def ir_i32_type() -> IR.IntegerType:
    """Create an IR unsigned 32-bit integer type."""
    int_type = IR.IntegerType.get_signless(32)
    assert isinstance(int_type, IR.IntegerType)
    return int_type


def ir_si32_type() -> IR.IntegerType:
    """Create an IR signed 32-bit integer type."""
    int_type = IR.IntegerType.get_signed(32)
    assert isinstance(int_type, IR.IntegerType)
    return int_type


def ir_enum_type(enum: EnumBase) -> IR.Type:
    """Create an IR enum type."""
    assert isinstance(enum, EnumBase)
    members = enum.enum_names()
    assert members
    type_asm = f"!hw.enum<{','.join(members)}>"
    enum_type = IR.Type.parse(type_asm)
    assert isinstance(enum_type, IR.Type)
    return enum_type


def ir_is_enum_type(ir_type: IR.Type | ConcatLHS) -> bool:
    """Check if an IR type is an enum type."""
    if isinstance(ir_type, ConcatLHS):
        return False
    assert isinstance(ir_type, IR.Type)
    type_asm = str(ir_type)
    return type_asm.startswith("!hw.enum<")


def ir_enum_type_width(ir_type: IR.Type) -> int:
    """Get the bit-width of an enum type."""
    type_asm = str(ir_type)
    assert type_asm.startswith("!hw.enum<") and type_asm[-1] == ">"
    members = type_asm[len("!hw.enum<") : -1].split(",")
    assert members
    nbits = (len(members) - 1).bit_length()
    return nbits


# No Python binding for hw.UnpackedArrayType. Handle it by parsing assembly.
def ir_unpacked_array_type(
    element_type: IR.Type, size_param: ParamConst
) -> IR.Type:
    """Create an IR unpacked array type."""
    assert isinstance(element_type, (IR.IntegerType, hwParamIntType))
    assert isinstance(size_param, ParamConst)
    size_value = size_param.param_value
    assert isinstance(size_value, int) and size_value > 0
    if size_param.is_literal:
        size_asm = str(size_value)
    else:
        size_asm = ir_param_asm_no_type(size_param)
    type_asm = f"!hw.uarray<{size_asm}x{element_type}>"
    array_type = IR.Type.parse(type_asm)
    assert isinstance(array_type, IR.Type)
    return array_type


def ir_is_unpacked_array(ir: Any) -> bool:
    """Check if an IR element is an unpacked array type."""
    if not isinstance(ir, sv.LogicOp):
        return False

    value = support.get_value(ir)
    value_type = ir_inner_value_type(value)
    type_asm = str(value_type)
    return type_asm.startswith("!hw.uarray<")


def ir_is_param_unpacked_array_type(ir_type: IR.Type) -> bool:
    """Check if an IR type is an unpacked array with parameterized size."""
    assert isinstance(ir_type, IR.Type)
    type_asm = str(ir_type)
    # !hw.uarray<#hw.param.decl.ref<...>x...>
    return type_asm.startswith("!hw.uarray<#hw.param.decl.ref")


def ir_array_size(ir: sv.LogicOp) -> int:
    """Get the size of an unpacked array IR element."""
    assert isinstance(ir, sv.LogicOp)
    value = support.get_value(ir)
    value_type = ir_inner_value_type(value)

    # !hw.uarray<16xi8> -> 16
    type_asm = str(value_type)
    assert type_asm.startswith("!hw.uarray<")
    start = type_asm.find("<") + 1
    end = type_asm.find("x", start)
    size = int(type_asm[start:end])
    return size


def ir_struct_type_width(ir_type: hwStructType) -> int:
    """Get the width of a packed struct type."""
    assert isinstance(ir_type, hwStructType)
    total_width = 0
    for field in ir_type.get_fields():
        field_type = ir_resolve_type(field[1])
        if isinstance(field_type, hwStructType):
            width = ir_struct_type_width(field_type)
        else:
            assert isinstance(field_type, IR.IntegerType)
            width = field_type.width
        total_width += width
    return total_width


def ir_type_width(ir_type: IR.Type | ConcatLHS) -> int:
    """Get the width of an IR type."""
    assert isinstance(ir_type, (IR.Type, ConcatLHS))

    # Concatenation at LHS
    if isinstance(ir_type, ConcatLHS):
        return ir_type.width

    # Resolve type aliases and unwrap inout types to get the inner type.
    inner_type = ir_resolve_type(ir_type)

    # Parameterized integer type
    if isinstance(inner_type, hwParamIntType):
        return 0  # Special value to indicate parameterized width

    # Enum type
    if ir_is_enum_type(inner_type):
        return ir_enum_type_width(inner_type)

    # Packed struct
    if isinstance(inner_type, hwStructType):
        return ir_struct_type_width(inner_type)

    # Integer type
    assert isinstance(inner_type, IR.IntegerType)
    return inner_type.width


# Temp interface for not supporting parameterized widths.
def ir_width(ir: Any) -> int:
    """Get the width of an non-parameterized IR element."""
    # Concatenation at LHS
    if isinstance(ir, ConcatLHS):
        return ir.width

    value_type = ir_inner_value_type(ir)
    assert not isinstance(value_type, hwParamIntType)
    return ir_type_width(value_type)


def ir_width_and_type(ir: Any) -> tuple[int, IR.Type | ConcatLHS]:
    """Get the width and IR type of an IR element."""
    # Concatenation at LHS
    if isinstance(ir, ConcatLHS):
        return ir.width, ir

    value_type = ir_inner_value_type(ir)
    return ir_type_width(value_type), value_type


def ir_is_indexable(ir: Any) -> bool:
    """Check if an IR element can be indexed.

    In Verilog, only direct signals (wires, regs, ports) can be indexed,
    not expression results.
    """
    assert not isinstance(ir, (int, str, float, bool))

    # Unpacked array
    if ir_is_unpacked_array(ir):
        return True

    value_type = ir_inner_value_type(ir)

    # Parameterized integer type
    if isinstance(value_type, hwParamIntType):
        return True

    # Only integer vectors are indexable.
    if not isinstance(value_type, IR.IntegerType):
        return False
    if value_type.width <= 1:
        return False

    # Bits constants and expressions are not indexable.
    # White list:
    #
    # Input port, logic
    if isinstance(ir, (IR.BlockArgument, sv.LogicOp)):
        return True

    # Bitcast, instance output port, structure field, inout results
    return ir_is_result_of(
        ir,
        "hw.bitcast",
        "hw.instance",
        "hw.struct_extract",
        "sv.array_index_inout",
        "sv.read_inout",
        "sv.struct_field_inout",
    )


def ir_is_indexable_lhs(ir: Any) -> bool:
    """Check if an IR element can be indexed at LHS of an assignment."""
    if isinstance(ir, sv.LogicOp):
        return True
    return ir_is_result_of(ir, "sv.array_index_inout", "sv.struct_field_inout")


# IR values
#
def ir_rvalue(ir: Any) -> IR.Value:
    """Get the right value of an IR operation."""
    if isinstance(ir, (sv.LogicOp, sv.RegOp)):
        ir_result = sv.read_inout(ir)
    elif ir_is_result_of(ir, "sv.array_index_inout", "sv.struct_field_inout"):
        ir_result = sv.read_inout(ir)
    else:
        ir_result = support.get_value(ir)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_sv_force_cast(to_type: IR.Type, value: IR.Value) -> IR.Value:
    """Force-cast a value to a different IR type via sv.VerbatimExprOp.

    Use this as an escape hatch when hw.bitcast is not applicable:
    - Target type is a typedef (struct/enum): hw.bitcast may spill a temp wire
    - Source or target is a parameterized-width type: hw.bitcast rejects it

    The cast relies on Verilog implicit packed-type assignment compatibility.
    The generated Verilog contains only the source expression with no
    annotation, making the conversion invisible. Use with care.
    """
    assert isinstance(to_type, IR.Type)
    assert isinstance(value, IR.Value)
    ir_result = sv.verbatim_expr(to_type, "{{0}}", [value])
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_is_result_of(ir: Any, *owners: str) -> bool:
    """Check if an IR element is an OpResult of given operations."""
    if not isinstance(ir, IR.Value):
        return False
    op = ir.owner
    op_name = ir_operation_name(op)
    return op_name != "" and op_name in owners


# IR operation queries
#
def ir_last_op() -> Any:
    """Get the last operation in the current insertion point block."""
    insertion_point = IR.InsertionPoint.current
    assert isinstance(insertion_point, IR.InsertionPoint)
    block = insertion_point.block
    assert isinstance(block, IR.Block)
    operations = block.operations

    # Empty block
    if not operations:
        return None

    # Inserting at end of the block
    ref_op = insertion_point.ref_operation
    if ref_op is None:
        return operations[-1]

    # Position by a reference operation
    idx = len(operations) - 1
    while operations[idx] != ref_op:
        idx -= 1
        assert idx >= 0
    if idx > 0:
        return operations[idx - 1]
    return None


def ir_operation_name(ir: Any) -> str:
    """Get the operation name of an IR element if it is an operation."""
    if hasattr(ir, "operation"):
        ir_op = ir.operation
        assert isinstance(ir_op, IR.Operation)
        return ir_op.name
    else:
        return ""


def ir_signal_name(ir: Any) -> str:
    """Get the signal name of an IR element."""
    # Input port
    if isinstance(ir, IR.BlockArgument):
        assert isinstance(ir.owner, IR.Block)
        module = ir.owner.owner
        assert isinstance(module, hw.HWModuleOp)
        name = module.type.input_names[ir.arg_number]  # type: ignore
        assert isinstance(name, str)
        return name

    # Logic
    if isinstance(ir, sv.LogicOp):
        name = ir.name.value
        assert isinstance(name, str)
        return name

    # sv.read_inout
    if ir_is_result_of(ir, "sv.read_inout"):
        inout = ir.owner.operands[0]
        if ir_is_result_of(inout, "sv.logic"):
            name = inout.owner.attributes["name"].value
            assert isinstance(name, str)
            return name

    assert False, "UNIMPLEMENTED"


# IR constant operations
#
def ir_i32_op(value: int) -> IR.Value:
    """Create a hw.constant operation for a 32-bit signless integer (i32)."""
    assert isinstance(value, int)
    i32_type = IR.IntegerType.get_signless(32)
    ir_result = hw.constant(IR.IntegerAttr.get(i32_type, value))
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_constant_op(
    int_type: int | IR.Type,
    value: int,
    int_registry: ParameterizedIntRegistry | None = None,
) -> IR.Value:
    """Create a hw.constant operation with given integer width or type."""
    assert isinstance(value, int)

    # Width as the integer type
    if isinstance(int_type, int):
        width = int_type
        assert width > 0
        # High bits may be lost for widths > 64.
        assert value == 0 or width <= 64
        ir_result = hw.constant(ir_integer_attr(width, value))
        assert isinstance(ir_result, IR.Value)
        return ir_result

    # IntegerType
    if isinstance(int_type, IR.IntegerType):
        ir_result = hw.constant(IR.IntegerAttr.get(int_type, value))
        assert isinstance(ir_result, IR.Value)
        return ir_result

    # hw.ParamIntType
    assert isinstance(int_type, hwParamIntType)
    assert isinstance(int_registry, ParameterizedIntRegistry)
    return int_registry.parameterized_int(int_type, value)


def ir_enum_constant_op(ir_type: hwTypeAliasType, member: str) -> IR.Value:
    """Create a hw.enum.constant operation for an enum member."""
    assert isinstance(ir_type, hwTypeAliasType)  # for typedef
    assert isinstance(member, str)
    field_attr = IR.Attribute.parse(f"#hw.enum.field<{member}, {ir_type}>")
    ir_result = hw.enum_constant(ir_type, field_attr)
    assert isinstance(ir_result, IR.Value)
    return ir_result


# IR operations
#
def ir_extract_op(value: IR.Value, start: int, width: int) -> IR.Value:
    """Create a comb.extract operation: value[width-1 : start]."""
    assert isinstance(value, IR.Value)
    assert isinstance(start, int) and isinstance(width, int)
    result_type = ir_integer_type(width)
    ir_result = comb.extract(result_type, value, start)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_sub_one_op(value: IR.Value) -> IR.Value:
    """Create a subtraction operation: value - 1."""
    assert isinstance(value, IR.Value)
    op = value.owner
    op_name = ir_operation_name(op)

    # Fold the constant value if possible.
    if op_name == "hw.constant":
        const = op.attributes["value"]
        assert isinstance(const, IR.IntegerAttr)
        new_const = IR.IntegerAttr.get(const.type, const.value - 1)
        ir_result = hw.constant(new_const)
        assert isinstance(ir_result, IR.Value)
        return ir_result

    # Optimize: (expr + 32'h1) - 1  -> expr.
    if op_name == "comb.add":
        rhs = op.operands[1]
        assert isinstance(rhs, IR.Value)
        rhs_op = rhs.owner
        rhs_op_name = ir_operation_name(rhs_op)
        assert rhs_op_name
        if rhs_op_name == "hw.constant":
            const = rhs_op.attributes["value"]
            assert isinstance(const, IR.IntegerAttr)
            assert isinstance(const.type, IR.IntegerType)
            if const.type.width == 32 and const.value == 1:
                ir_result = op.operands[0]
                assert isinstance(ir_result, IR.Value)
                return ir_result

    # Create comb.sub operation.
    value_type = ir_value_type(value)
    one = ir_constant_op(value_type, 1)
    ir_result = comb.sub(value, one)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_add_zero_op(value: IR.Value) -> IR.Value:
    """Create an addition operation (tagged index expression): value + 0."""
    assert isinstance(value, IR.Value)
    value_type = ir_value_type(value)
    zero = ir_constant_op(value_type, 0)
    ir_result = comb.add([value, zero])
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_invert_op(
    value: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a bitwise NOT operation: ~x -> x ^ -1."""
    assert isinstance(value, IR.Value)
    value_type = ir_value_type(value)
    neg_one = _ir_neg_one_op(value_type, int_registry)
    ir_result = comb.xor([value, neg_one])
    assert isinstance(ir_result, IR.Value)
    return ir_result


def _ir_neg_one_op(
    int_type: IR.Type, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    # Parameterized integer
    if isinstance(int_type, hwParamIntType):
        return ir_constant_op(int_type, -1, int_registry)

    # Regular integer (<= 64 bits)
    assert isinstance(int_type, IR.IntegerType)
    width = int_type.width
    if width <= 64:
        return ir_constant_op(width, -1)

    # For large widths, use comb.replicate to create a value of all 1s.
    one = ir_constant_op(1, 1)
    ir_type = ir_integer_type(width)
    ir_result = comb.replicate(ir_type, one)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_pass_op(
    value: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a unary plus operation: +x -> x (identity operation)."""
    assert isinstance(value, IR.Value)
    return value  # Pass through unchanged


def ir_negate_op(
    value: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a negation operation: -x -> 0 - x."""
    assert isinstance(value, IR.Value)
    value_type = ir_value_type(value)
    zero = ir_constant_op(value_type, 0, int_registry)
    ir_result = comb.sub(zero, value)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_bool_bit_op(
    value: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Convert a value to a boolean bit: Bool(x) -> x != 0."""
    assert isinstance(value, IR.Value)
    value_type = ir_value_type(value)
    if isinstance(value_type, IR.IntegerType) and value_type.width == 1:
        return value
    zero = ir_constant_op(value_type, 0, int_registry)
    ir_op = comb.NeOp.create(value, zero)
    ir_result = ir_op.result.value  # Builder.OpOperand.OpResult
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_bool_not_op(
    value: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a boolean NOT operation: !x -> Bool(x) ^ 1."""
    value_bool = ir_bool_bit_op(value, int_registry)
    one = ir_constant_op(1, 1)
    ir_result = comb.xor([value_bool, one])
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_bool_and_op(
    *operands: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a boolean AND operation: x && y && ... -> Bool(x) & Bool(y)..."""
    assert len(operands) >= 2
    bool_operands = [ir_bool_bit_op(x, int_registry) for x in operands]
    ir_result = comb.and_(bool_operands)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_bool_or_op(
    *operands: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a boolean OR operation: x || y || ... -> Bool(x) | Bool(y)..."""
    assert len(operands) >= 2
    bool_operands = [ir_bool_bit_op(x, int_registry) for x in operands]
    ir_result = comb.or_(bool_operands)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_reduce_and_op(
    value: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a reduce AND operation: x.AO -> x == -1."""
    assert isinstance(value, IR.Value)
    value_type = ir_value_type(value)
    neg_one = _ir_neg_one_op(value_type, int_registry)
    ir_op = comb.EqOp.create(value, neg_one)
    ir_result = ir_op.result.value  # Builder.OpOperand.OpResult
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_reduce_or_op(
    value: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a reduce OR operation: x.NZ -> x != 0."""
    assert isinstance(value, IR.Value)
    value_type = ir_value_type(value)
    zero = ir_constant_op(value_type, 0, int_registry)
    ir_op = comb.NeOp.create(value, zero)
    ir_result = ir_op.result.value  # Builder.OpOperand.OpResult
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_reduce_nor_op(
    value: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a reduce NOR operation: x.Z -> x == 0."""
    assert isinstance(value, IR.Value)
    value_type = ir_value_type(value)
    zero = ir_constant_op(value_type, 0, int_registry)
    ir_op = comb.EqOp.create(value, zero)
    ir_result = ir_op.result.value  # Builder.OpOperand.OpResult
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_reduce_xor_op(
    value: IR.Value, int_registry: ParameterizedIntRegistry
) -> IR.Value:
    """Create a reduce XOR operation: x.P -> parity(x)."""
    assert isinstance(value, IR.Value)
    ir_result = comb.parity(value)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_concat_op(*values: IR.Value) -> IR.Value:
    """Create a comb.concat operation: cat(x, ...) -> {x, ...}."""
    assert len(values) >= 1
    assert all(isinstance(value, IR.Value) for value in values)
    ir_result = comb.concat(values)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_replicate_op(count: int, *values: IR.Value) -> IR.Value:
    """Create a comb.replicate operation: rep(n, x, ...) -> n{x, ...}."""
    assert isinstance(count, int)
    assert len(values) >= 1
    if len(values) == 1:
        value_ir = values[0]
        assert isinstance(value_ir, IR.Value)
    else:
        value_ir = ir_concat_op(*values)
    value_width = ir_width(value_ir)
    result_width = value_width * count
    result_type = ir_integer_type(result_width)
    ir_result = comb.replicate(result_type, value_ir)
    assert isinstance(ir_result, IR.Value)
    return ir_result


def ir_assign_op(lhs: Any, rhs: IR.Value, op: str) -> None:
    """Create an assignment operation with necessary type casting."""
    assert isinstance(rhs, IR.Value)
    assert op in ("@=", "/=", "<<=")
    lhs_type = ir_value_type(lhs)
    rhs_type = ir_value_type(rhs)
    if lhs_type != rhs_type:
        if ir_is_param_int_type(lhs_type):
            assert ir_is_param_int_type(rhs_type)
            rhs = ir_sv_force_cast(lhs_type, rhs)
        else:
            rhs = hw.bitcast(lhs_type, rhs)
            assert isinstance(rhs, IR.Value)
    assign_ops = {
        "@=": sv.AssignOp,
        "/=": sv.BPAssignOp,
        "<<=": sv.PAssignOp,
    }
    assign_ops[op](lhs, rhs)


# SystemVerilog system functions
#
def ir_sv_bits_call(value: IR.Value) -> IR.Value:
    """Create a $bits() system function call."""
    assert isinstance(value, IR.Value)
    out_type = ir_i32_type()
    ir_result = sv.system(out_type, "bits", [value])
    assert isinstance(ir_result, IR.Value)
    return ir_result


# sv.verbatim: new line and comment
#
def ir_match_sv_verbatim(ir: Any, text: str) -> bool:
    """Check if an IR element is an sv.verbatim with the given text string."""
    assert isinstance(text, str)
    if ir is None:
        return False
    op_name = ir_operation_name(ir)
    if op_name != "sv.verbatim":
        return False
    opview = ir.opview
    assert isinstance(opview, sv.VerbatimOp)
    return opview.format_string.value == text  # type: ignore


def ir_is_sv_newline(ir: Any) -> bool:
    """Check if an IR element is a Verilog newline."""
    return ir_match_sv_verbatim(ir, "")


def ir_sv_newline() -> sv.VerbatimOp | None:
    """Create a Verilog newline. Merge with previous if possible."""
    last_op = ir_last_op()
    if ir_is_sv_newline(last_op):
        return None
    return sv.verbatim("", [])


def ir_sv_force_newline() -> sv.VerbatimOp:
    """Force creating a Verilog new line."""
    return sv.verbatim("", [])


def ir_sv_comment_line(comment: str) -> None:
    """Create a Verilog comment line."""
    sv.verbatim(f"// {comment}", [])


def ir_sv_comment_code(code_lines: Sequence[str]) -> None:
    """Insert Verilog comment for the given source code lines."""

    def count_indent(line: str) -> int:
        n = len(line)
        for i in range(n):
            if line[i] != " ":
                return i
        return n

    # The first non-empty line
    assert code_lines
    min_indent = 0
    for line in code_lines:
        if line.strip():
            min_indent = count_indent(line)
            break
    # Get the minimum indent
    for line in code_lines:
        if line.strip():
            min_indent = min(min_indent, count_indent(line))

    # Use // for short comments, /* ... */ for longer comments
    if len(code_lines) <= 3:
        for line in code_lines:
            if line.strip():
                unindented = line[min_indent:]
            else:
                unindented = ""
            sv.verbatim(f"// {unindented}", [])
    else:
        sv.verbatim("/*", [])
        for line in code_lines:
            if line.strip():
                unindented = line[min_indent:]
            else:
                unindented = ""
            sv.verbatim("  " + unindented, [])
        sv.verbatim(" */", [])


# IR representation
#
def ir_type_name(ir: Any) -> str:
    """Get the type name of a CIRCT IR element."""
    return ir.__class__.__name__


def ir_to_str(ir: Any) -> str:
    """Get the pretty-form representation of a CIRCT IR element."""
    assert hasattr(ir, "operation")
    with io.StringIO() as output:
        ir.operation.print(
            file=output, enable_debug_info=False, print_generic_op_form=False
        )
        result = output.getvalue()
    return result


def ir_to_raw_str(ir: Any) -> str:
    """Get the generic-form representation of a CIRCT IR element."""
    assert hasattr(ir, "operation")
    with io.StringIO() as output:
        ir.operation.print(
            file=output, enable_debug_info=False, print_generic_op_form=True
        )
        result = output.getvalue()
    return result
