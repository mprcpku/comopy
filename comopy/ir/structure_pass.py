# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Generate structural IR entities from a circuit tree.
"""

from typing import Any, Callable

import circt
import circt.ir as IR
from circt.dialects import hw, sv

# Suppress type checking for CIRCT classes not exported in Python.
from circt.dialects.hw import InOutType as hwInOutType  # type: ignore
from circt.dialects.hw import ModulePort as hwModulePort  # type: ignore
from circt.dialects.hw import (
    ModulePortDirection as hwModulePortDirection,  # type: ignore
)
from circt.dialects.hw import ModuleType as hwModuleType  # type: ignore
from circt.dialects.hw import ParamDeclAttr as hwParamDeclAttr  # type: ignore
from circt.dialects.hw import ParamIntType as hwParamIntType  # type: ignore
from circt.dialects.hw import StructType as hwStructType  # type: ignore
from circt.dialects.hw import TypeAliasType as hwTypeAliasType  # type: ignore
from circt.support import BackedgeBuilder

import comopy.spyre as sr
from comopy.bitvals import Bits, ParamConst
from comopy.config import IRConfig, get_comopy_context
from comopy.utils import BasePass, CodePosition, FuncCodeInfo, SRSyntaxError

from .circt_ir import *
from .circt_param import *
from .object_parser import ObjectParser
from .parser_defs import *
from .patch_directive import *

# Handlers for SPYRE object types
_sr_handlers: dict[type, Callable] = {}


# Decorator for SPYRE type handlers
def handler(Type: type[sr.CircuitObject]) -> Callable:
    def _handler(func):
        assert issubclass(Type, sr.CircuitObject)
        assert Type not in _sr_handlers
        _sr_handlers[Type] = func
        return func

    return _handler


class StructurePass(BasePass):
    """A pass to generate structural IR entities from a circuit tree."""

    # Configuration
    config: IRConfig

    # Cache for all hw.HWModuleOp operations in current MLIR module
    hw_module_cache: dict[type[sr.RawModule], hw.HWModuleOp]

    # Default type scope
    type_scope: hw.TypeScopeOp

    # Current module information
    module_node: sr.CircuitNode
    module_obj: sr.RawModule
    module_symbols: dict[str, Any]  # name -> IR entity
    obj_parser: ObjectParser
    localparam_ip: IR.InsertionPoint

    def __call__(self, tree: sr.CircuitNode) -> sr.CircuitNode:
        assert isinstance(tree, sr.CircuitNode)
        assert tree.is_root and tree.is_assembled_module
        top_obj = tree.obj
        assert isinstance(top_obj, sr.RawModule)
        top_cls = type(top_obj).__name__
        if top_obj.ir:
            raise RuntimeError(
                f"IR has already been generated for {top_cls}({top_obj.name})."
            )
        assert tree.ir_top is None

        self.config = get_comopy_context().ir_config
        self.hw_module_cache = {}
        with IR.Context() as ctx, IR.Location.unknown(), BackedgeBuilder():
            circt.register_dialects(ctx)  # type: ignore

            # MLIR module, the root container for all IR entities
            mlir_module = IR.Module.create()
            tree.attach_ir_top(mlir_module)
            with IR.InsertionPoint(mlir_module.body):
                # Create the default type scope
                self.type_scope = hw.TypeScopeOp.create(DEFAULT_TYPE_SCOPE)

                # All modules in the depth-first order (define-before-use)
                for node in tree.iter_postorder(sr.RawModule):
                    assert node.is_assembled_module
                    assert isinstance(node.obj, sr.RawModule)
                    module_type = type(node.obj)
                    if module_type not in self.hw_module_cache:
                        hw_module = self.generate_module(node)
                        assert isinstance(hw_module, hw.HWModuleOp)
                        self.hw_module_cache[module_type] = hw_module

                # Remove empty type scope if no types are defined
                if not self.type_scope.body.operations:
                    self.type_scope.erase()

        return tree

    def generate_module(self, module_node: sr.CircuitNode) -> hw.HWModuleOp:
        # Set up current module information.
        self.module_node = module_node
        assert isinstance(module_node.obj, sr.RawModule)
        self.module_obj = module_node.obj
        self.module_symbols = {}

        # Create a hw.HWModuleOp operation for the SPYRE module.
        params = self.__declare_module_parameters(self.module_obj)
        hw_module = hw.HWModuleOp(
            name=self.module_obj.__class__.__name__, parameters=params
        )
        self.module_obj.attach_ir(hw_module)
        self.obj_parser = ObjectParser(module_node, self.module_symbols)

        # Initialize module type.
        ports = self.__get_all_ports(self.module_obj)
        module_ports = []
        for port_name, port_type, port_dir in ports:
            name = IR.StringAttr.get(str(port_name))
            port = hwModulePort(name, port_type, port_dir)
            module_ports.append(port)
        hw_module_type = hwModuleType.get(module_ports)
        hw_module.attributes["module_type"] = IR.TypeAttr.get(hw_module_type)

        # Create hw.HWModuleOp body.
        entry_block = hw_module.add_entry_block()
        with IR.InsertionPoint(entry_block):
            # In CIRCT, output ports are driven by hw.OutputOp.
            # Create an auto variable for each output port for later use.
            output_comment = sv.verbatim(COMMENT_OUTPUT_VARS, [])
            output_vars = []
            for port_name, port_type, port_dir in ports:
                if port_dir != hwModulePortDirection.OUTPUT:
                    continue
                var_name = auto_module_output(port_name)
                io_type = hwInOutType.get(port_type)
                if isinstance(port_type, (IR.IntegerType, hwParamIntType)):
                    var_op = sv.LogicOp(io_type, var_name)
                else:
                    assert isinstance(port_type, hwTypeAliasType)
                    var_op = sv.RegOp(io_type, var_name)
                output_vars.append(var_op)
                self.add_symbol(var_name, var_op)
            if output_vars:
                ir_sv_newline()
            else:
                output_comment.erase()

            # Create placeholder for local parameters.
            sv.verbatim(COMMENT_LOCALPARAMS, [])
            marker_op = sv.verbatim(COMMENT_LOCALPARAMS_END, [])
            self.localparam_ip = IR.InsertionPoint(marker_op)

            # Generate IR for all module elements.
            for elem in module_node.elements:
                ir_op = self.__generate_element_ir(elem)
                self.add_symbol(elem.name, ir_op)

            # Read values from the output vars and pass them to hw.OutputOp.
            ir_sv_force_newline()  # Mark the end of the module body
            output_values = []
            for var in output_vars:
                output_values.append(ir_rvalue(var))
            hw.OutputOp(output_values)

        return hw_module

    @staticmethod
    def __declare_module_parameters(
        module_obj: sr.RawModule,
    ) -> list[hwParamDeclAttr]:
        params = []
        for name in module_obj.param_names:
            param = module_obj.get_module_param(name)
            param_decl_attr = ir_param_decl_attr(param)

            # Register parameter types for parameterized widths.
            value = param.param_value
            if isinstance(value, Bits) and value.is_parameterized:
                assert value == 0
                param_type = param_decl_attr.param_type  # type: ignore
                module_obj.register_ir_type(param_type, value.width_param)

            params.append(param_decl_attr)
        return params

    def __get_all_ports(
        self, module_obj: sr.RawModule
    ) -> list[tuple[str, IR.Type, hwModulePortDirection]]:
        ports = []
        for port in module_obj.all_ports:
            assert port.is_port
            assert isinstance(port, (sr.Wire, sr.Logic, sr.PackedStruct))
            port_type = self.get_ir_type(port)
            if port.is_input_port:
                port_dir = hwModulePortDirection.INPUT
            else:
                assert port.is_output_port
                port_dir = hwModulePortDirection.OUTPUT
            ports.append((port.name, port_type, port_dir))
        return ports

    def __generate_element_ir(self, node: sr.CircuitNode) -> Any:
        for Type, func in _sr_handlers.items():
            if isinstance(node.obj, Type):
                return func(self, node)
        raise SRSyntaxError(
            node.code_pos,
            f"Unsupported SPYRE object type '{node.obj.__class__.__name__}'.",
        )

    # Symbol table
    #
    def add_symbol(self, name: str, ir: Any) -> None:
        assert name not in self.module_symbols
        assert ir is not None
        self.module_symbols[name] = ir

    def get_symbol(self, name: str) -> Any:
        assert name in self.module_symbols
        return self.module_symbols[name]

    # IR type
    #
    def get_ir_type(self, obj: sr.CircuitObject) -> IR.Type:
        # Enum typedef
        if isinstance(obj, sr.EnumBase):
            enum_type = ir_enum_type(obj)
            self.__declare_type(obj, enum_type)
            type_name = obj.__class__.__name__
            type_ref = hwTypeAliasType.get(
                DEFAULT_TYPE_SCOPE, type_name, enum_type
            )
            return type_ref

        # Logic typedef
        if isinstance(obj, sr.Logic) and obj.is_typedef_logic:
            if isinstance(obj._TYPE_WIDTH, int):
                logic_type = ir_integer_type(obj._TYPE_WIDTH)
                self.__declare_type(obj, logic_type)
                type_name = obj.__class__.__name__
                type_ref = hwTypeAliasType.get(
                    DEFAULT_TYPE_SCOPE, type_name, logic_type
                )
                return type_ref
            else:
                # Parameterized width logic typedef
                assert False, "NOT IMPLEMENTED"

        # Logic, Wire
        if isinstance(obj, (sr.Logic, sr.Wire)):
            # Parameterized width
            if obj.is_parameterized:
                width_param = obj.width_param
                if obj.is_port:
                    if isinstance(width_param, sr.LocalParam):
                        raise SRSyntaxError(
                            obj.node.code_pos,
                            f"Width of port '{obj.name}' cannot be "
                            "parameterized by a localparam.",
                        )
                    if not width_param.all_leaf_nodes_of(
                        (int, sr.ModuleParam)
                    ):
                        raise SRSyntaxError(
                            obj.node.code_pos,
                            f"Width of port '{obj.name}' can only be "
                            "parameterized by module parameters.",
                        )
                param_int_type = ir_param_int_type(width_param)
                self.module_obj.register_ir_type(param_int_type, width_param)
                return param_int_type

            # Fixed width
            return ir_integer_type(obj.nbits)

        # Unpacked array
        if isinstance(obj, sr.SignalArray):
            element = obj.elem_template
            element_type = self.get_ir_type(element)
            array_type = ir_unpacked_array_type(element_type, obj.size_param)
            if obj.is_parameterized:
                self.module_obj.register_ir_type(array_type, obj.size_param)
            return array_type

        # Packed structure
        if isinstance(obj, sr.PackedStruct):
            struct_type = self.__hw_struct_type(obj)
            self.__declare_type(obj, struct_type)
            type_name = obj.__class__.__name__
            type_ref = hwTypeAliasType.get(
                DEFAULT_TYPE_SCOPE, type_name, struct_type
            )
            return type_ref

        assert False, "NOT IMPLEMENTED"

    def __declare_type(self, obj: sr.CircuitObject, hw_type: IR.Type) -> None:
        assert isinstance(obj, sr.CircuitObject)
        name = obj.__class__.__name__
        assert isinstance(hw_type, IR.Type)
        symtab = IR.SymbolTable(self.type_scope)
        if name not in symtab:
            # Create type declaration
            with IR.InsertionPoint(self.type_scope.body):
                hw.TypedeclOp.create(name, hw_type)
            return

        # Verify the existing declaration matches the requested type
        decl = symtab[name]
        assert isinstance(decl, hw.TypedeclOp)
        ir_type = IR.TypeAttr(decl.type_).value  # type: ignore
        if ir_type != hw_type:
            raise SRSyntaxError(
                obj.node.code_pos,
                f"Type '{name}' already declared with different definition."
                f"\n- Declared: {ir_type}"
                f"\n- New:      {hw_type}",
            )

    def __hw_struct_type(self, struct: sr.PackedStruct) -> hwStructType:
        fields = []
        for field in struct.all_fields:
            field_type = self.get_ir_type(field)
            fields.append((field.name, field_type))
        return hwStructType.get(fields)

    # Handlers for module structural elements
    #
    @handler(sr.LocalParam)
    def handle_LocalParam(self, node: sr.CircuitNode) -> sv.LocalParamOp:
        lparam = node.obj
        assert isinstance(lparam, sr.LocalParam)
        name = lparam.param_name
        value = lparam.param_value
        assert isinstance(value, (int, Bits))
        need_patch = False

        # Create local parameter from an expression.
        if lparam.is_expr:
            if not lparam.all_leaf_nodes_of((int, Bits, sr.ModuleParam)):
                raise SRSyntaxError(
                    node.code_pos,
                    f"Invalid expression in definition of localparam '{name}'."
                    "\n- In localparam definitions, references to other "
                    "localparams are not allowed."
                    "\n- Only integer and Bits types are supported.",
                )
            if isinstance(value, int):
                lparam_type = ir_i32_type()
            elif isinstance(value, Bits):
                if value.is_parameterized:
                    assert False, "NOT IMPLEMENTED"
                lparam_type = ir_integer_type(value.nbits)
            value_attr = ir_param_expr_attr(lparam)
            with self.localparam_ip:
                lparam_ir = sv.LocalParamOp(
                    value_attr, name, results=[lparam_type]
                )
                assert isinstance(lparam_ir, sv.LocalParamOp)
            return lparam_ir

        # Create local parameter from a constant value.
        if isinstance(value, int):
            # Integer
            # CIRCT can only generate `localparam [31:0] LOCAL_PARAM`,
            # so always use unsigned i32 type.
            # The integer value may be negative. Do not use ir_i32_attr().
            lparam_type = ir_i32_type()
            value_attr = ir_integer_attr(32, value)
            if value < 0:
                need_patch = True
        elif isinstance(value, Bits):
            if value.is_parameterized:
                # Parameterized width Bits
                width_param = value.width_param
                lparam_type = ir_param_int_type(width_param)
                self.module_obj.register_ir_type(lparam_type, width_param)
                value_attr = ir_i32_attr(value.unsigned)
            else:
                # Fixed width Bits
                lparam_type = ir_integer_type(value.nbits)
                value_attr = ir_integer_attr(value.nbits, value.unsigned)
        with self.localparam_ip:
            if need_patch:
                # Patch: localparam [31:0] name = unsigned; --> ...= signed;
                patch = StatementPatch(
                    id=f"{self.module_obj.name}::LP_{name}",
                    old=rf" {name} = \d+;",
                    new=rf" {name} = {value};",
                    reason="I32 signed",
                )
                ir_sv_comment_line(patch.render())
            lparam_ir = sv.LocalParamOp(
                value_attr, name, results=[lparam_type]
            )
            assert isinstance(lparam_ir, sv.LocalParamOp)
        return lparam_ir

    @handler(sr.Logic)
    def handle_Logic(
        self, node: sr.CircuitNode
    ) -> IR.BlockArgument | sv.LogicOp | sv.RegOp:
        logic = node.obj
        assert isinstance(logic, sr.Logic)

        # Input typedef-logic/enum port
        if logic.is_input_port:
            assert logic.is_typedef_logic or logic.is_enum
            module_ir = self.module_obj.ir
            port_ir = ir_get_module_input(module_ir, logic.name)
            assert isinstance(port_ir, IR.BlockArgument)
            return port_ir

        # Output typedef-logic/enum port
        if logic.is_output_port:
            assert logic.is_typedef_logic or logic.is_enum
            var_name = auto_module_output(logic.name)
            port_ir = self.get_symbol(var_name)
            assert isinstance(port_ir, sv.RegOp)
            return port_ir

        # Enum variable
        if isinstance(logic, sr.EnumBase):
            enum_type = self.get_ir_type(logic)
            io_type = hwInOutType.get(enum_type)
            assert isinstance(enum_type, hwTypeAliasType)
            return sv.RegOp(io_type, logic.name)

        # Logic variable
        logic_type = self.get_ir_type(logic)
        io_type = hwInOutType.get(logic_type)
        if isinstance(logic_type, hwTypeAliasType):
            # For typedef types, use sv.RegOp to avoid invalid "logic Type ..."
            return sv.RegOp(io_type, logic.name)
        else:
            return sv.LogicOp(io_type, logic.name)

    @handler(sr.Wire)
    def handle_Wire(
        self, node: sr.CircuitNode
    ) -> IR.BlockArgument | sv.LogicOp:
        port = node.obj
        assert isinstance(port, sr.Wire)
        assert port.is_port and node.owner is self.module_node
        assert not port.is_inout_port, "NOT IMPLEMENTED"

        # Input wire port
        if port.is_input_port:
            module_ir = self.module_obj.ir
            port_ir = ir_get_module_input(module_ir, port.name)
            assert isinstance(port_ir, IR.BlockArgument)
            return port_ir

        # Output wire port
        assert port.is_output_port
        var_name = auto_module_output(port.name)
        port_ir = self.get_symbol(var_name)
        assert isinstance(port_ir, sv.LogicOp)
        return port_ir

    @handler(sr.PackedStruct)
    def handle_PackedStruct(
        self, node: sr.CircuitNode
    ) -> IR.BlockArgument | sv.RegOp:
        struct = node.obj
        assert isinstance(struct, sr.PackedStruct)

        # Input struct port
        if struct.is_input_port:
            module_ir = self.module_obj.ir
            port_ir = ir_get_module_input(module_ir, struct.name)
            assert isinstance(port_ir, IR.BlockArgument)
            return port_ir

        # Output struct port
        if struct.is_output_port:
            var_name = auto_module_output(struct.name)
            port_ir = self.get_symbol(var_name)
            assert isinstance(port_ir, sv.RegOp)
            return port_ir

        # Struct variable
        # Note: Use sv.RegOp instead of sv.LogicOp for typedef types.
        # CIRCT generates "TypeName var;" for sv.RegOp (correct),
        # but "logic TypeName var;" for sv.LogicOp (invalid in Verilog).
        struct_type = self.get_ir_type(struct)
        io_type = hwInOutType.get(struct_type)
        return sv.RegOp(io_type, struct.name)

    @handler(sr.SignalArray)
    def handle_Array(self, node: sr.CircuitNode) -> sv.LogicOp:
        array = node.obj
        assert isinstance(array, sr.SignalArray)
        array_type = self.get_ir_type(array)
        io_type = hwInOutType.get(array_type)
        return sv.LogicOp(io_type, array.name)

    @handler(sr.RawModule)
    def handle_ModuleInst(self, node: sr.CircuitNode) -> hw.InstanceOp:
        submodule = node.obj
        assert isinstance(submodule, sr.RawModule)
        hw_submodule = self.hw_module_cache.get(type(submodule))
        assert isinstance(hw_submodule, hw.HWModuleOp)
        submodule_type = hw_submodule.type  # type: ignore
        assert isinstance(submodule_type, hwModuleType)
        input_names = list(submodule_type.input_names)
        output_names = list(submodule_type.output_names)

        # Emit a comment for the instance.
        ir_sv_newline()
        module_name = hw_submodule.name.value  # type: ignore
        ir_sv_comment_line(f"{module_name} {submodule.name}")
        if self.config.comment_instance:
            code_pos = node.code_pos
            assert isinstance(code_pos, CodePosition)
            assert isinstance(code_pos.func_info, FuncCodeInfo)
            code_line = code_pos.func_info.code_lines[code_pos.lineno - 1]
            ir_sv_comment_code([code_line])

        # Patch for the instance segment.
        patch = SegmentPatch(
            id=f"{self.module_obj.name}::Sub_{submodule.name}",
            reason="Submodule",
        )
        ir_sv_comment_line(patch.render_begin())

        # Prepare connected parameters.
        conn_param_attrs = {}
        for name, value in submodule.param_conns.items():
            if isinstance(value, int):
                conn_param_attrs[name] = ir_si32_attr(value)
            elif isinstance(value, Bits):
                # SPYRE rejects Bits literals with parameterized width.
                assert not value.is_parameterized
                value_attr = ir_integer_attr(value.nbits, value.unsigned)
                conn_param_attrs[name] = value_attr
            else:
                assert isinstance(value, ParamConst)
                if value.param_name:
                    value_attr = ir_param_ref_attr(value)
                else:
                    assert value.is_expr
                    value_attr = ir_param_expr_attr(value)
                conn_param_attrs[name] = value_attr

        # Build all parameter declarations, even if some have default values.
        param_decls, param_values = self.__build_inst_parameters(
            hw_submodule, conn_param_attrs
        )

        # Specialize all port types.
        input_types = []
        for input in submodule_type.input_types:
            if ir_is_param_int_type(input):
                spec_type = ir_specialize_param_int_type(input, param_values)
                input_types.append(spec_type)
            else:
                input_types.append(input)
        output_types = []
        for output in submodule_type.output_types:
            if ir_is_param_int_type(output):
                spec_type = ir_specialize_param_int_type(output, param_values)
                output_types.append(spec_type)
            else:
                output_types.append(output)

        # Prepare input port connections.
        ports = submodule.all_ports
        conns = submodule.port_conns
        assert len(ports) == len(conns)
        port_conns = {p.name: (p, conn) for p, conn in zip(ports, conns)}
        inputs = []
        for i, name in enumerate(input_names):
            port, conn = port_conns[name]
            assert isinstance(port, (sr.Wire, sr.Logic, sr.PackedStruct))
            assert not port.is_inout_port, "NOT IMPLEMENTED"
            assert port.is_input_port

            input_type = input_types[i]
            if conn is None:  # Don't use `if conn:`; const 0 is also valid.
                # Create an auto variable for unconnected port.
                var_name = auto_inst_port(submodule.name, port.name)
                peer_ir = self.__declare_auto_var(input_type, var_name)
            elif isinstance(conn, int):
                # Assembler has checked the integer width.
                peer_ir = ir_constant_op(port.nbits, conn)
            else:
                _, peer_ir = self.obj_parser(conn, node.code_pos)
            # Coerce the input peer to the expected type if necessary.
            peer_ir = self.__coerce_input_peer(node, peer_ir, input_type, name)
            inputs.append(peer_ir)

        # Create hw.InstanceOp operation.
        inst_ir = hw.InstanceOp(
            results_=output_types,
            instanceName=submodule.name,
            moduleName=hw_submodule.name.value,  # type: ignore
            inputs=inputs,
            argNames=input_names,
            resultNames=output_names,
            parameters=IR.ArrayAttr.get(param_decls),
        )
        assert isinstance(inst_ir, hw.InstanceOp)

        # Connect output ports.
        output_var_ip = IR.InsertionPoint(inst_ir)
        for i, name in enumerate(output_names):
            assert name in port_conns
            port, conn = port_conns[name]
            assert isinstance(port, (sr.Wire, sr.Logic, sr.PackedStruct))
            assert not port.is_inout_port, "NOT IMPLEMENTED"
            assert port.is_output_port

            if conn is None:
                # Create an auto variable for unconnected port.
                # Note: Auto variables for output ports must be declared after
                # the submodule is instantiated, otherwise CIRCT cannot
                # optimize out the temporary signals.
                output_type = output_types[i]
                var_name = auto_inst_port(submodule.name, port.name)
                with output_var_ip:
                    peer_ir = self.__declare_auto_var(output_type, var_name)
                ir_assign_op(peer_ir, inst_ir.results[i], "@=")
            else:
                _, peer_ir = self.obj_parser(conn, node.code_pos, at_lhs=True)
                if self.__output_peer_type_matches(
                    node, peer_ir, output_types[i], name
                ):
                    ir_assign_op(peer_ir, inst_ir.results[i], "@=")
                else:
                    # Types differ: use an auto variable as intermediate so
                    # that ir_assign_op() handles the bitcast to the peer.
                    output_type = output_types[i]
                    var_name = auto_inst_port(submodule.name, port.name)
                    with output_var_ip:
                        auto_var = self.__declare_auto_var(
                            output_type, var_name
                        )
                    ir_assign_op(auto_var, inst_ir.results[i], "@=")
                    ir_assign_op(peer_ir, ir_rvalue(auto_var), "@=")

        # Finish the instance.
        ir_sv_comment_line(patch.render_end())
        ir_sv_newline()
        return inst_ir

    @staticmethod
    def __build_inst_parameters(
        hw_module: hw.HWModuleOp, conn_param_attrs: dict[str, IR.Attribute]
    ) -> tuple[list[hwParamDeclAttr], dict[str, IR.Attribute]]:
        param_decls: list[hwParamDeclAttr] = []
        param_values: dict[str, IR.Attribute] = {}
        for param_decl in hw_module.parameters:
            assert isinstance(param_decl, hwParamDeclAttr)
            name = param_decl.name
            if name in conn_param_attrs:
                # Get the specialized parameter type.
                param_type = param_decl.param_type
                assert isinstance(param_type, IR.Type)
                if ir_is_param_int_type(param_type):
                    param_type = ir_specialize_param_int_type(
                        param_type, param_values
                    )

                # Check the connected parameter value.
                value_attr = conn_param_attrs[name]
                value_type = value_attr.type
                assert isinstance(value_type, IR.Type)
                if value_type != param_type:
                    if isinstance(value_attr, IR.IntegerAttr):
                        value = value_attr.value
                        value_type = value_attr.type
                        assert isinstance(value_type, IR.IntegerType)
                        width = value_type.width
                        value = value & ((1 << width) - 1)  # Mask to the width
                        # Coerce integer literal to the parameter type.
                        # The width has been checked by the SPYRE assembler.
                        value_attr = IR.IntegerAttr.get(param_type, value)
                        patch = render_seg_subst(
                            old=rf"\.{name}\(.*d.*\)",
                            new=rf".{name}({width}'h{value:X})",
                        )
                        ir_sv_comment_line(patch)
                    else:
                        assert False, "NOT IMPLEMENTED"

                # Create a new parameter declaration with the connected value.
                decl_attr = hwParamDeclAttr.get(name, param_type, value_attr)
                param_decls.append(decl_attr)
                param_values[name] = value_attr
            else:
                # Use the default value from the module definition.
                param_decls.append(param_decl)
                param_values[name] = param_decl.value
        return param_decls, param_values

    def __declare_auto_var(
        self, ir_type: IR.Type, name: str
    ) -> sv.RegOp | sv.LogicOp:
        ir_pytype = ir_type_to_pytype(ir_type)
        assert not isinstance(ir_pytype, hwInOutType)
        io_type = hwInOutType.get(ir_type)
        if isinstance(ir_pytype, (IR.IntegerType, hwParamIntType)):
            var_ir = sv.LogicOp(io_type, name)
        else:
            assert isinstance(ir_pytype, hwTypeAliasType)
            var_ir = sv.RegOp(io_type, name)
        self.add_symbol(name, var_ir)
        return var_ir

    def __coerce_input_peer(
        self,
        node: sr.CircuitNode,
        peer_ir: IR.Value,
        input_type: IR.Type,
        input_name: str,
    ) -> IR.Value:
        assert isinstance(input_type, IR.Type)

        # Check whether the peer type matches the input type.
        peer_width, peer_type = ir_width_and_type(peer_ir)
        assert isinstance(peer_type, IR.Type)
        input_inner_type = ir_resolve_type(input_type)
        input_width = ir_type_width(input_inner_type)
        if peer_type == input_inner_type:
            return ir_rvalue(peer_ir)

        # Enum type
        if ir_is_enum_type(input_inner_type):
            raise SRSyntaxError(
                node.code_pos,
                f"Assignment to enum input port '{input_name}' requires "
                "the same enum type.",
            )

        # Parameterized width
        if self.__param_width_types_mismatch(input_inner_type, peer_type):
            raise SRSyntaxError(
                node.code_pos,
                f"Parameterized width mismatch for input port '{input_name}'.",
            )

        # Coerce the peer to the input type.
        assert peer_width == input_width
        # Use ir_sv_force_cast() instead of hw.bitcast():
        # In port connection context, hw.bitcast spills a temporary wire.
        # The temp wire is declared as "wire TypeName _GEN = ...", which is
        # invalid Verilog syntax when TypeName is a typedef (struct/enum).
        return ir_sv_force_cast(input_type, ir_rvalue(peer_ir))

    def __output_peer_type_matches(
        self,
        node: sr.CircuitNode,
        peer_ir: IR.Value,
        output_type: IR.Type,
        output_name: str,
    ) -> bool:
        assert isinstance(output_type, IR.Type)

        # Check whether the peer type matches the output type.
        peer_width, peer_type = ir_width_and_type(peer_ir)
        assert isinstance(peer_type, IR.Type)
        output_inner_type = ir_resolve_type(output_type)
        output_width = ir_type_width(output_inner_type)
        if peer_type == output_inner_type:
            return True

        # Enum type
        if ir_is_enum_type(peer_type):
            raise SRSyntaxError(
                node.code_pos,
                f"Assignment from output port '{output_name}' "
                "to an enum requires the same enum type.",
            )

        # Parameterized width
        if self.__param_width_types_mismatch(peer_type, output_inner_type):
            raise SRSyntaxError(
                node.code_pos,
                "Parameterized width mismatch for "
                f"output port '{output_name}'.",
            )

        assert peer_width == output_width
        return False

    @staticmethod
    def __param_width_types_mismatch(
        lhs_type: IR.Type, rhs_type: IR.Type
    ) -> bool:
        if ir_is_param_int_type(lhs_type) or ir_is_param_int_type(rhs_type):
            return lhs_type != rhs_type
        return False
