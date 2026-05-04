# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Analyze SPYRE objects and find corresponding IR entities.
"""

from contextlib import contextmanager
from functools import wraps
from typing import Any

import circt.ir as IR
from circt.dialects import hw, sv

# Suppress type checking for CIRCT classes not exported in Python.
from circt.dialects.hw import StructType as hwStructType  # type: ignore

import comopy.spyre as sr
from comopy.bitvals import Bits, Bits1
from comopy.utils import CodePosition, SRSyntaxError

from .circt_ir import *
from .parser_defs import *


@contextmanager
def parsing_context(code_pos: CodePosition | None):
    try:
        yield
    except SRSyntaxError as e:
        # Patch message with code position
        assert e.node is None
        if code_pos:
            e.attach_code_pos(code_pos)
        raise e


class ObjectParser:
    """Analyzes SPYRE objects and finds corresponding IR entities."""

    module_node: sr.CircuitNode
    symbols: dict[str, Any]  # name -> IR entity
    code_pos: CodePosition | None
    at_lhs: bool
    query_id_only: bool  # Avoid generating redundant IR entities

    def __init__(
        self, module_node: sr.CircuitNode, symbols: dict[str, Any]
    ) -> None:
        assert isinstance(module_node, sr.CircuitNode)
        assert module_node.is_assembled_module
        assert isinstance(module_node.obj, sr.RawModule)
        assert isinstance(module_node.obj.ir, hw.HWModuleOp)
        self.module_node = module_node
        self.symbols = symbols
        self.code_pos = None
        self.at_lhs = False
        self.query_id_only = False

    # Interface
    #
    def __call__(
        self,
        obj: Any,
        code_pos: CodePosition | None = None,
        at_lhs: bool = False,
        query_id_only: bool = False,
    ) -> tuple[str, Any]:
        """Return the dependency ID and corresponding IR entity."""
        self.code_pos = code_pos
        self.at_lhs = at_lhs
        self.query_id_only = query_id_only
        match obj:
            case Bits():
                # Reject Bits expressions that lack corresponding AST nodes.
                e = SRSyntaxError(
                    None,
                    "Bits constant or expression is "
                    "not supported as a signal.",
                )
                if self.code_pos:
                    e.attach_code_pos(self.code_pos)
                raise e
            case sr.CircuitObject():
                return self.circuit_object_ir(obj)
            case sr.SignalSlice():
                return self.signal_slice_ir(obj)
        assert False, "UNIMPLEMENTED"

    # Symbol table
    #
    def lookup_symbol(self, name: str) -> Any:
        assert name in self.symbols
        return self.symbols[name]

    # Context
    #
    # Decorator for parsing functions, catching syntax exceptions
    @staticmethod
    def parsing(func: Callable) -> Callable:
        @wraps(func)
        def func_with_context(self, *args, **kwargs):
            with parsing_context(self.code_pos):
                return func(self, *args, **kwargs)

        return func_with_context

    @parsing
    def circuit_object_ir(self, obj: sr.CircuitObject) -> tuple[str, Any]:
        assert isinstance(obj, sr.CircuitObject)
        assert obj.assembled
        obj_node = obj.node
        assert isinstance(obj_node, sr.CircuitNode)

        # Retrieve hierarchy from module node to object node
        all_nodes = obj_node.get_hierarchy_till(self.module_node.name)
        if not (all_nodes and all_nodes[0] is self.module_node):
            raise SRSyntaxError(
                None,
                f"Circuit object {obj_node.full_name} is not accessible "
                "from current module.",
            )

        # Module attribute
        if len(all_nodes) == 2:
            node = all_nodes[1]
            if node.obj.is_input_port:
                if self.at_lhs:
                    raise SRSyntaxError(
                        None,
                        f"Cannot assign to input port '{node.name}'.",
                    )
                module_obj = self.module_node.obj
                assert isinstance(module_obj, sr.RawModule)
                ir = ir_get_module_input(module_obj.ir, node.name)
                assert isinstance(ir, IR.BlockArgument)
                return node.name, ir
            if node.obj.is_output_port:
                ir_name = auto_module_output(node.name)
            else:
                ir_name = node.name
            ir = self.lookup_symbol(ir_name)
            if isinstance(obj, sr.RawModule):
                # Submodule instance
                assert isinstance(ir, hw.InstanceOp)
                return node.name, ir
            return node.name, self.__access_signal_ir(ir)

        # Submodule port
        container = all_nodes[1].obj
        if isinstance(container, sr.RawModule):
            dep_id = f"{container.name}.{all_nodes[2].name}"
            submodule_ir = self.lookup_symbol(container.name)
            assert isinstance(submodule_ir, hw.InstanceOp)
            return dep_id, self.__submodule_port(all_nodes[1:], submodule_ir)

        # Structure field
        if isinstance(container, sr.PackedStruct):
            dep_id = container.name
            struct_ir = self.lookup_symbol(container.name)
            assert isinstance(struct_ir, sv.RegOp)
            return dep_id, self.__struct_field(all_nodes[1:], struct_ir)

        assert False, "UNIMPLEMENTED"

    def __access_signal_ir(
        self, ir_op: IR.Value | sv.LogicOp | sv.RegOp
    ) -> IR.Value | sv.LogicOp | sv.RegOp:
        assert isinstance(ir_op, (IR.Value, sv.LogicOp, sv.RegOp))
        return ir_op if self.at_lhs else ir_rvalue(ir_op)

    def __submodule_port(
        self, nodes: list[sr.CircuitNode], submodule_ir: hw.InstanceOp
    ) -> IR.Value | sv.LogicOp | sv.RegOp | None:
        assert len(nodes) >= 2
        submodule_name = nodes[0].name
        port = nodes[1].obj
        port_full_name = f"{submodule_name}.{port.name}"
        if not port.is_port:
            raise SRSyntaxError(
                None,
                f"Circuit object {port_full_name} is not a port.",
            )
        assert not port.is_inout_port, "UNIMPLEMENTED"
        assert isinstance(port, (sr.Wire, sr.Logic, sr.PackedStruct))

        # Check accessibility
        # No auto variable:  Multiple drivers checked by the assembler.
        if port.is_input_port and not self.at_lhs:
            raise SRSyntaxError(
                None,
                f"Cannot read submodule input port {port_full_name}.",
            )
        if port.is_output_port:
            # LHS: Multiple drivers checked by the assembler.
            assert not self.at_lhs

        # Get auto port variable
        if self.query_id_only:
            return None
        var_name = auto_inst_port(submodule_name, port.name)
        var_ir = self.lookup_symbol(var_name)
        assert isinstance(var_ir, (sv.LogicOp, sv.RegOp))

        # Further access (structure field)
        if len(nodes) > 2:
            assert isinstance(var_ir, sv.RegOp)
            return self.__struct_field(nodes[1:], var_ir)

        # Direct port access
        return self.__access_signal_ir(var_ir)

    def __struct_field(
        self, nodes: list[sr.CircuitNode], struct_ir: sv.RegOp
    ) -> IR.Value:
        if len(nodes) != 2:
            # Nested structure field...
            assert False, "UNIMPLEMENTED"

        field = nodes[1].obj
        assert isinstance(field, sr.Logic)

        struct_type = ir_inner_value_type(struct_ir)
        assert isinstance(struct_type, hwStructType)
        field_index = struct_type.get_field_index(field.name)  # type: ignore
        assert field_index != IR.UnitAttr.get()  # Checked by the assembler.
        field_ir = sv.struct_field_inout(struct_ir, field.name)
        return self.__access_signal_ir(field_ir)

    @parsing
    def signal_slice_ir(
        self, obj: sr.SignalSlice
    ) -> tuple[str, IR.Value | None]:
        assert isinstance(obj, sr.SignalSlice)

        # Owner signal
        signal = obj.owner
        assert isinstance(signal, sr.Signal)
        id, signal_ir = self.circuit_object_ir(signal)
        if self.query_id_only:
            return id, None
        if isinstance(ir_inner_value_type(signal_ir), hwStructType):
            assert False, "UNIMPLEMENTED"

        # Slice key
        if isinstance(obj.key, slice):
            if obj.key.stop is None:
                key = slice(obj.key.start, signal.nbits, obj.key.step)
            else:
                key = obj.key
            return id, self.__slice_ir(signal_ir, key)
        elif isinstance(obj.key, tuple):
            return id, self.__part_select_ir(signal_ir, obj.key)
        else:
            return id, self.__index_ir(signal_ir, obj.key)

    def __slice_ir(self, signal_ir: Any, key: slice) -> IR.Value:
        assert key.step is None  # Checked by the assembler.
        start = key.start if key.start is not None else 0
        if not isinstance(start, int):
            raise SRSyntaxError(
                None, "Lower bound must be an integer constant."
            )
        stop = key.stop
        if not isinstance(stop, int):
            raise SRSyntaxError(
                None, "Upper bound must be an integer constant."
            )
        assert 0 <= start < stop  # Checked by the assembler.
        return self.__access_slice(signal_ir, start, stop - start)

    def __part_select_ir(self, signal_ir: Any, key: tuple) -> IR.Value:
        assert len(key) in (2, 3)  # Checked by the assembler.
        base = key[0]
        if not isinstance(base, int):
            raise SRSyntaxError(
                None, "Part-select base must be an integer constant."
            )
        width = key[1]
        if not isinstance(width, int):
            raise SRSyntaxError(
                None, "Part-select width must be an integer constant."
            )
        if len(key) == 3:
            dir = key[2]
            assert isinstance(dir, Bits1)  # Checked by the assembler.
            if dir == 1:
                assert width > 0  # Checked by the assembler.
                width = -width
        if width > 0:
            return self.__access_part(signal_ir, base, width, descending=False)
        else:
            return self.__access_part(signal_ir, base, -width, descending=True)

    def __index_ir(self, signal_ir: Any, index: int) -> IR.Value:
        if not isinstance(index, int):
            raise SRSyntaxError(None, "Index must be an integer constant.")
        return self.__access_slice(signal_ir, index, 1)

    def __access_slice(
        self, signal_ir: Any, base: int, width: int
    ) -> IR.Value:
        assert isinstance(base, int)
        assert isinstance(width, int) and width > 0

        # LHS
        if self.at_lhs:
            assert isinstance(signal_ir, sv.LogicOp)
            base_ir = ir_i32_op(base)
            return sv.indexed_part_select_inout(signal_ir, base_ir, width)

        # RHS
        assert isinstance(signal_ir, IR.Value)
        ir_op = ir_extract_op(signal_ir, base, width)
        return ir_rvalue(ir_op)

    def __access_part(
        self, signal_ir: Any, base: int, width: int, descending: bool
    ) -> IR.Value:
        assert isinstance(base, int)
        assert isinstance(width, int) and width > 0
        base_ir = ir_i32_op(base)

        # LHS
        if self.at_lhs:
            assert isinstance(signal_ir, sv.LogicOp)
            return sv.indexed_part_select_inout(
                signal_ir, base_ir, width, decrement=descending
            )

        # RHS
        assert isinstance(signal_ir, IR.Value)
        return sv.indexed_part_select(
            signal_ir, base_ir, width, decrement=descending
        )
