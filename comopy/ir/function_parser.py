# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Parse a Python function representing a connection or behavioral block.
"""

import ast
from contextlib import contextmanager
from functools import wraps
from itertools import chain
from types import FunctionType
from typing import Any, Callable, NamedTuple, Sequence

import circt.ir as IR
import circt.support as ir_support
from circt.dialects import comb, hw, sv

# Suppress type checking for CIRCT classes not exported in Python.
from circt.dialects.hw import StructType as hwStructType  # type: ignore
from circt.dialects.hw import TypeAliasType as hwTypeAliasType  # type: ignore

import comopy.spyre as sr
from comopy.bits import DESC
from comopy.bitvals import BitPat, Bits, Bits1, Bool
from comopy.config import IRConfig, get_comopy_context
from comopy.spyre import cat, rep
from comopy.utils import CodePosition, FuncCodeInfo, SRSyntaxError

from .aux_ir import *
from .circt_ir import *
from .circt_param import *
from .object_parser import ObjectParser
from .parser_defs import *
from .patch_directive import *


class ExprContext(NamedTuple):
    """Expression parsing context."""

    at_lhs: bool = False  # Whether at the left-hand side of an assignment
    in_concat: bool = False  # Whether in a concatenation expression
    connecting: bool = False  # Whether in a connection (@=) statement


@contextmanager
def parsing_context(func_info: FuncCodeInfo):
    try:
        yield
    except SRSyntaxError as e:
        # Patch message with code position for AST node
        if e.node:
            assert isinstance(e.node, ast.AST)
            e.attach_code_info(func_info, e.node)
        raise e


class FunctionParser(ast.NodeVisitor):
    """An AST visitor that parses functions as connection or behavioral blocks.

    Analyze the AST of a Python function, check its syntax and symbols, and
    translate it into CIRCT IR.
    """

    # Configuration
    config: IRConfig

    # MLIR information
    type_scope_symbol_tables: dict[str, IR.SymbolTable]

    # Module information
    module_node: sr.CircuitNode
    module_obj: sr.RawModule
    module_ir: hw.HWModuleOp
    module_symbols: dict[str, Any]  # IR entities collected for hw.HWModuleOp
    localparam_ip: IR.InsertionPoint
    builder_ips: dict[str, IR.InsertionPoint]
    obj_parser: ObjectParser
    constant_exprs: dict[IR.Value, Bits]  # IR -> constant value
    forced_i32_exprs: dict[IR.Value, ForcedI32Type]
    int_registry: ParameterizedIntRegistry
    patch_counter: int  # Counter for unique patch IDs
    inst_writes: dict[str, sr.Behavior]
    conn_writes: dict[str, sr.Behavior]
    comb_writes: dict[str, sr.Behavior]
    seq_writes: dict[str, sr.Behavior]

    # Block information
    func_info: FuncCodeInfo
    is_seq: bool
    arg_self: str
    locals: dict[str, Any]
    globals: dict[str, Any]
    loop_vars: dict[str, LoopVar]
    node_ast_stack: list[ast.AST]  # Node AST stack for tracking node path
    body_deps_stack: list[sr.Dependency]  # Dependencies for nested bodies

    # Statement information
    need_stmt_comment: bool
    stmt_patches: list[StatementPatch]
    expr_ctx_stack: list[ExprContext]  # Expression contexts for statements
    stmt_deps: sr.Dependency  # Dependency for current statement

    def __init__(
        self,
        module_node: sr.CircuitNode,
        localparam_ip: IR.InsertionPoint,
        type_scopes: Sequence[hw.TypeScopeOp],
    ) -> None:
        super().__init__()
        assert isinstance(localparam_ip, IR.InsertionPoint)
        assert isinstance(module_node, sr.CircuitNode)
        assert module_node.is_assembled_module
        assert isinstance(module_node.obj, sr.RawModule)

        # Configuration
        self.config = get_comopy_context().ir_config

        # MLIR information
        self.type_scope_symbol_tables = {}
        for type_scope in type_scopes:
            assert isinstance(type_scope, hw.TypeScopeOp)
            scope_name = type_scope.sym_name.value
            assert scope_name not in self.type_scope_symbol_tables
            symbol_table = IR.SymbolTable(type_scope)
            self.type_scope_symbol_tables[scope_name] = symbol_table

        # Module information
        self.module_node = module_node
        self.module_obj = module_node.obj
        self.module_ir = self.module_obj.ir
        assert isinstance(self.module_ir, hw.HWModuleOp)
        self.module_symbols = ir_get_module_symbols(self.module_ir)
        self.localparam_ip = localparam_ip
        self.builder_ips = {}
        self.obj_parser = ObjectParser(module_node, self.module_symbols)
        self.constant_exprs = {}
        self.forced_i32_exprs = {}
        self.int_registry = ParameterizedIntRegistry(self.localparam_ip)
        self.patch_counter = 0
        self.inst_writes = {}
        self.conn_writes = {}
        self.comb_writes = {}
        self.seq_writes = {}

        # Block information
        self.is_seq = False
        self.arg_self = ""
        self.locals = {}
        self.globals = {}
        self.loop_vars = {}
        self.node_ast_stack = []
        self.body_deps_stack = []

        # Statement information
        self.need_stmt_comment = True
        self.stmt_patches = []
        self.expr_ctx_stack = []
        self.stmt_deps = sr.Dependency()

    # Interface methods
    #
    def behavior(self, block: sr.Behavior, func_info: FuncCodeInfo) -> None:
        assert isinstance(block, sr.Behavior)
        assert isinstance(func_info, FuncCodeInfo)
        self.func_info = func_info
        self.is_seq = block.kind == sr.Behavior.Kind.SEQ_BLOCK
        self.node_ast_stack = []

        assert block.deps.reads == set()
        assert block.deps.writes == set()
        self.body_deps_stack = [block.deps]
        match block.kind:
            case sr.Behavior.Kind.MODULE_INST:
                assert isinstance(block.inst, sr.ModuleInst)
                self.parse_submodule(block.inst)
                self.inst_writes |= {s: block for s in block.deps.writes}
            case sr.Behavior.Kind.CONNECTION:
                assert isinstance(block.conn, sr.Connection)
                if block.conn.internal:
                    self.parse_port_connection(block.conn)
                    # Update block ID: [conn]dst -> [conn]dst_signal
                    assert len(block.deps.writes) == 1
                    target_id = list(block.deps.writes)[0]
                    block.set_conn_target_id(target_id)
                else:
                    builder_ip = self.__get_builder_ip(block.func_name)
                    with builder_ip:
                        self.parse_connection(block.conn)
                self.conn_writes |= {s: block for s in block.deps.writes}
            case sr.Behavior.Kind.COMB_BLOCK:
                assert callable(block.func)
                self.parse_comb_block(block.func)
                self.comb_writes |= {s: block for s in block.deps.writes}
            case sr.Behavior.Kind.SEQ_BLOCK:
                assert callable(block.func)
                assert not block.edges.pos_edges
                assert not block.edges.neg_edges
                self.parse_seq_block(block.func, block.edges)
                self.seq_writes |= {s: block for s in block.deps.writes}
        assert not self.node_ast_stack
        assert len(self.body_deps_stack) == 1

    def __get_builder_ip(self, builder_func_name: str) -> IR.InsertionPoint:
        if builder_func_name in self.builder_ips:
            return self.builder_ips[builder_func_name]

        # Create a new insertion point for the builder function.
        comment_text = f"// @build {builder_func_name}()"
        ir_sv_newline()
        sv.verbatim(comment_text, [])
        marker_op = ir_sv_force_newline()
        builder_ip = IR.InsertionPoint(marker_op)
        self.builder_ips[builder_func_name] = builder_ip
        return builder_ip

    def verify_module_driving(self) -> None:
        module_class = self.module_obj.__class__.__name__
        all_writes = set(self.inst_writes.keys())
        all_writes |= set(self.conn_writes.keys())
        all_writes |= set(self.comb_writes.keys())
        all_writes |= set(self.seq_writes.keys())

        # Check driving for output ports
        for port in self.module_obj.all_ports:
            assert port.is_port
            assert isinstance(port, (sr.Wire, sr.Logic, sr.PackedStruct))
            if port.is_input_port:
                all_writes.add(port.name)
            elif port.is_output_port:
                if port.name not in all_writes:
                    raise SRSyntaxError(
                        port.node.code_pos,
                        f"In module {module_class}, output port "
                        f"'{port.name}' is not driven.",
                    )
            else:
                assert port.is_inout_port
                assert False, "UNIMPLEMENTED"

        # Check driving for behavioral blocks
        all_blocks = chain(
            self.module_node.inst_blocks,
            self.module_node.conn_blocks,
            self.module_node.comb_blocks,
            self.module_node.seq_blocks,
        )
        for block in all_blocks:
            if block.kind == sr.Behavior.Kind.MODULE_INST:
                assert isinstance(block.inst, sr.ModuleInst)
                part = block.inst.module_obj.name
            else:
                part = f"{block.func_name}()"
            for signal in block.deps.reads:
                if signal in all_writes:
                    continue

                if "." in signal:
                    submodule_name, _ = signal.split(".", 1)
                    assert hasattr(self.module_obj, submodule_name)
                    obj = getattr(self.module_obj, submodule_name)
                    assert isinstance(obj, sr.RawModule)
                else:
                    assert hasattr(self.module_obj, signal)
                    obj = getattr(self.module_obj, signal)
                    # Allow SignalArray undriven, e.g. read-only memories
                    if isinstance(obj, sr.SignalArray):
                        continue
                raise SRSyntaxError(
                    obj.node.code_pos,
                    f"In {module_class}.{part}, '{signal}' is not driven.",
                )

    # Type scopes
    def get_typedef(self, type_name: str, scope: str = "") -> hwTypeAliasType:
        if scope == "":
            scope = DEFAULT_TYPE_SCOPE
        # Get the type declaration.
        assert scope in self.type_scope_symbol_tables
        symbol_table = self.type_scope_symbol_tables[scope]
        assert type_name in symbol_table
        type_decl = symbol_table[type_name]
        assert isinstance(type_decl, hw.TypedeclOp)
        # Create hw.TypeAliasType for the typedef type.
        type_attr = IR.TypeAttr(type_decl.type_).value  # type: ignore
        type_ref = hwTypeAliasType.get(scope, type_name, type_attr)
        assert isinstance(type_ref, hwTypeAliasType)
        return type_ref

    # Parameterized width/size types
    def get_parameterized_type_width(self, param_type: IR.Type) -> int:
        type_info = self.module_obj.query_ir_type(param_type)
        assert isinstance(type_info, ParamConst)
        assert isinstance(type_info.param_value, int)
        width = type_info.param_value
        assert width > 0
        return width

    # Symbol table
    #
    def add_symbol(self, name: str, ir: Any) -> None:
        assert name not in self.module_symbols
        assert ir is not None
        self.module_symbols[name] = ir

    def get_symbol(self, name: str) -> Any:
        assert name in self.module_symbols
        return self.module_symbols[name]

    # Constant expressions in the current module
    #
    def is_constant_expr(self, expr: Any) -> bool:
        expr = self.__ir_value(expr)
        return expr in self.constant_exprs

    def __ir_value(self, expr: Any) -> IR.Value:
        assert not isinstance(expr, int)
        ir_value = ir_support.get_value(expr)
        assert isinstance(ir_value, IR.Value)
        return ir_value

    def add_constant_expr(self, expr: IR.Value, value: Bits | bool) -> None:
        if isinstance(value, bool):
            value = Bits(1, value)
        assert isinstance(value, Bits)
        assert isinstance(expr, IR.Value)
        self.constant_exprs[expr] = value

    def constant_expr_value(self, expr: IR.Value) -> Bits:
        assert isinstance(expr, IR.Value)
        assert expr in self.constant_exprs
        return self.constant_exprs[expr]

    # Forced i32 expressions in the current module
    #
    # CIRCT IR requires all integers to have a fixed width. Some expressions
    # are forced to i32 type as a workaround to enable flexible-width behavior
    # similar to Verilog integer literals that can adapt to context-dependent
    # widths during operations.
    #
    def is_forced_i32_expr(self, expr: Any) -> bool:
        expr = self.__ir_value(expr)
        return expr in self.forced_i32_exprs

    def add_forced_i32_expr(
        self, expr: IR.Value, forced_type: ForcedI32Type
    ) -> None:
        assert isinstance(expr, IR.Value)
        self.forced_i32_exprs[expr] = forced_type

    def forced_i32_expr_type(self, expr: IR.Value) -> ForcedI32Type:
        assert isinstance(expr, IR.Value)
        assert expr in self.forced_i32_exprs
        return self.forced_i32_exprs[expr]

    # Unique patch ID
    def next_patch_id(self) -> str:
        self.patch_counter += 1
        module_name = self.module_ir.name.value
        return auto_temp_wire(module_name, self.patch_counter)

    # Context
    #
    # Decorator for parsing functions, catching syntax exceptions
    @staticmethod
    def parsing(func: Callable) -> Callable:
        @wraps(func)
        def func_with_context(self, *args, **kwargs) -> Any:
            with parsing_context(self.func_info):
                return func(self, *args, **kwargs)

        return func_with_context

    # Context for parsing expressions
    @contextmanager
    def expr_context(
        self, at_lhs: bool, in_concat: bool = False, connecting: bool = False
    ):
        context = ExprContext(at_lhs, in_concat, connecting)
        self.expr_ctx_stack.append(context)
        try:
            yield context
        finally:
            self.expr_ctx_stack.pop()

    @property
    def at_lhs(self) -> bool:
        assert self.expr_ctx_stack
        return self.expr_ctx_stack[-1].at_lhs

    @property
    def in_concat(self) -> bool:
        assert self.expr_ctx_stack
        return self.expr_ctx_stack[-1].in_concat

    @property
    def connecting(self) -> bool:
        assert self.expr_ctx_stack
        return self.expr_ctx_stack[-1].connecting

    @property
    def body_deps(self) -> sr.Dependency:
        assert self.body_deps_stack
        return self.body_deps_stack[-1]

    # Track node AST stack during traversal
    def visit(self, node: ast.AST) -> Any:
        self.node_ast_stack.append(node)
        try:
            return super().visit(node)
        finally:
            self.node_ast_stack.pop()

    # Behavioral blocks
    #
    @parsing
    def parse_submodule(self, inst: sr.ModuleInst) -> None:
        submodule = inst.module_obj
        assert isinstance(submodule, sr.RawModule)

        # Check module instance
        inst_id, inst_ir = self.obj_parser(submodule)
        assert inst_id == submodule.name
        assert isinstance(inst_ir, hw.InstanceOp)

        # Track dependency
        self.stmt_deps = self.body_deps
        for port in submodule.all_ports:
            assert port.is_port
            assert isinstance(port, (sr.Wire, sr.Logic, sr.PackedStruct))
            if port.is_input_port:
                dep_id = f"{inst_id}.{port.name}"
                self.stmt_deps.reads.add(dep_id)
            elif port.is_output_port:
                dep_id = f"{inst_id}.{port.name}"
                self.stmt_deps.writes.add(dep_id)
            else:
                assert port.is_inout_port
                assert False, "UNIMPLEMENTED"

    @parsing
    def parse_port_connection(self, conn: sr.Connection) -> None:
        assert conn.internal
        func = conn.func
        assign_ast = conn.assign_ast
        assert isinstance(assign_ast.op, ast.MatMult)
        assert conn.target_id == "dst"

        # Python symbols
        closure = self.__get_closure(func)
        self.arg_self = ""
        self.globals = closure["builder_globals"]
        self.locals = closure["builder_locals"]
        self.loop_vars = {}

        # Track dependency.
        self.stmt_deps = self.body_deps

        # Parse LHS.
        # Errors checked during module instantiation in StructurePass.
        assert isinstance(assign_ast.target, ast.Name)
        dst_name = assign_ast.target.id
        assert isinstance(dst_name, str) and dst_name in self.locals
        dst = self.locals[dst_name]
        assert isinstance(dst, sr.Connectable)
        dst_id, _ = self.obj_parser(dst, None, at_lhs=True, query_id_only=True)
        self.stmt_deps.writes.add(dst_id)

        # Verify target is fully driven.
        try:
            self.__verify_fully_driven(None, self.stmt_deps.writes)
        except SRSyntaxError as e:
            code_pos = CodePosition(self.func_info, conn.lineno)
            e.attach_code_pos(code_pos)
            raise e

        # Parse RHS.
        # Errors checked during module instantiation in StructurePass.
        assert isinstance(assign_ast.value, ast.Name)
        src_name = assign_ast.value.id
        assert isinstance(src_name, str) and src_name in self.locals
        src = self.locals[src_name]
        if isinstance(src, int):
            return
        assert isinstance(src, sr.Connectable)
        src_id, _ = self.obj_parser(
            src, None, at_lhs=False, query_id_only=True
        )
        self.stmt_deps.reads.add(src_id)

    @parsing
    def parse_connection(self, conn: sr.Connection) -> None:
        assert not conn.internal
        func = conn.func
        assign_ast = conn.assign_ast
        assert isinstance(assign_ast.op, ast.MatMult)

        # Python symbols
        closure = self.__get_closure(func)
        self.arg_self = ""
        self.globals = closure["builder_globals"]
        self.locals = closure["builder_locals"]
        self.loop_vars = {}

        # Prepare context.
        self.need_stmt_comment = False
        self.stmt_patches.clear()
        self.expr_ctx_stack = [ExprContext()]
        self.stmt_deps = self.body_deps
        marker_op = ir_sv_force_newline()

        # Parse LHS.
        with self.expr_context(at_lhs=True, connecting=True):
            lhs_ir = self.visit(assign_ast.target)
        assert not isinstance(lhs_ir, int)  # illegal in Python
        lhs_width, lhs_type = ir_width_and_type(lhs_ir)

        # Verify targets are fully driven.
        self.__verify_fully_driven(assign_ast.target, self.stmt_deps.writes)

        # Parse RHS.
        with self.expr_context(at_lhs=False, connecting=False):
            rhs = self.visit(assign_ast.value)
        if isinstance(rhs, int):
            rhs_ir = self.__int_constant(assign_ast.value, lhs_type, rhs)
        else:
            rhs_ir = rhs
        assert isinstance(rhs_ir, IR.Value)
        rhs_width, rhs_type = ir_width_and_type(rhs_ir)

        # LHS enum requires an exact type match; RHS enum only requires width
        # matching, as enum values can be assigned to non-enum types.
        if ir_is_enum_type(lhs_type):
            if lhs_type != rhs_type:
                raise SRSyntaxError(
                    assign_ast,
                    "Enum assignment requires the same enum type.",
                )

        # Check parameterized width.
        if self.__param_width_types_mismatch(lhs_type, rhs_type):
            raise SRSyntaxError(
                assign_ast,
                f"Parameterized width mismatch in assignment."
                f"\n- {FIX_PARAM_WIDTH}",
            )

        # Cast forced i32 operand if necessary.
        if self.is_forced_i32_expr(rhs_ir):
            assert rhs_width == 32
            rhs_ir = self.__cast_i32_in_assign(rhs_ir, lhs_width)
            rhs_width = lhs_width

        # Check operand widths.
        # SPYRE assembler checks widths, but some cases slip through:
        # - Python allows 'Bits8 = Bits8 and Bits8', but SPYRE may not.
        # - If-expr width may be limited by dry-run.
        # So, IR width checking is still required.
        op = "@="
        if lhs_width != rhs_width:
            raise SRSyntaxError(
                assign_ast,
                f"Width mismatch: Bits{lhs_width} {op} Bits{rhs_width}"
                f"\n- {FIX_WIDTH}",
            )

        # Create IR operation.
        if isinstance(lhs_ir, ConcatLHS):
            self.__assign_concat(lhs_ir, rhs_ir, op)
        else:
            ir_assign_op(lhs_ir, rhs_ir, op)
        self.__comment_stmt_code(assign_ast, marker_op)

    def __get_closure(self, func: Callable) -> dict[str, Any]:
        # Retrieve the closure variables for the function.
        # For connection blocks, the assembler injects builder's locals and
        # globals into the function's closure, allowing access to the
        # surrounding scope.
        closure = {}
        for i, var in enumerate(func.__code__.co_freevars):
            closure[var] = func.__closure__[i].cell_contents  # type: ignore
        return closure

    def __verify_fully_driven(
        self, target_node: ast.AST | None, writes: set[str]
    ) -> None:
        assert writes
        for signal_name in writes:
            signal = self.__get_signal(signal_name)

            # Ensure all bits are driven.
            # Driven bits are tracked by dry-run in SR stage.
            driven_bits = signal.data_driven
            expected_mask = (1 << signal.nbits) - 1
            if driven_bits.unsigned != expected_mask:
                raise SRSyntaxError(
                    target_node, f"Signal '{signal_name}' is not fully driven."
                )

    def __get_signal(self, name: str) -> sr.Signal:
        # Regular signal
        if "." not in name:
            signal = getattr(self.module_obj, name, None)
            assert isinstance(signal, sr.Signal)
            return signal

        # Submodule port
        parts = name.split(".")
        assert len(parts) == 2, "UNIMPLEMENTED"
        submodule_name, port_name = parts
        submodule = getattr(self.module_obj, submodule_name, None)
        assert isinstance(submodule, sr.RawModule)
        signal = getattr(submodule, port_name, None)
        assert isinstance(signal, (sr.Wire, sr.Logic, sr.PackedStruct))
        assert signal.is_port
        return signal

    def __param_width_types_mismatch(
        self, lhs_type: IR.Type | ConcatLHS, rhs_type: IR.Type | ConcatLHS
    ) -> bool:
        if ir_is_param_int_type(lhs_type) or ir_is_param_int_type(rhs_type):
            # Ignore parameter signedness in !hw.int types.
            # Necessary type coercion is applied in the assignment operation.
            return str(lhs_type) != str(rhs_type)
        return False

    # Adapt forced i32 expressions in assignment RHS via code patches.
    # Other contexts retain strict type checking.
    def __cast_i32_in_assign(self, expr: IR.Value, width: int) -> IR.Value:
        assert isinstance(expr, IR.Value)
        assert width > 0
        if width == 32:
            return expr

        # Name the spilled i32 expression for patching.
        # Note: LOCAL_PARAM has been handled by CIRCT.
        expr_types = (
            ForcedI32Type.MODULE_PARAM,
            ForcedI32Type.FUNCTION_RET,
            ForcedI32Type.CONSTANT_EXPR,
            ForcedI32Type.VARIABLE_EXPR,
        )
        if self.forced_i32_expr_type(expr) in expr_types:
            patch_id = self.next_patch_id()
            ir_attach_name_hint(expr, patch_id)
            self.stmt_patches.append(
                StatementPatch.spill_fold(patch_id, "I32 expr")
            )

        # Truncate the i32 expression.
        if width < 32:
            ir_result = ir_extract_op(expr, 0, width)

            # Patch: = expr[width-1:0]; ---> = expr;
            patch_id = self.next_patch_id()
            ir_attach_name_hint(ir_result, patch_id)
            self.stmt_patches.append(
                StatementPatch(
                    id=patch_id,
                    old=rf"= (.*?)\[{width-1}:0\];",
                    new=r"= \1;",
                    reason="I32 assign",
                )
            )

            return ir_result

        # Extend the i32 expression.
        padding_width = width - 32
        padding_ir = ir_constant_op(padding_width, 0)
        ir_result = ir_concat_op(padding_ir, expr)

        # Patch: = {padding, expr}; ---> = $signed(expr);
        patch_id = self.next_patch_id()
        ir_attach_name_hint(ir_result, patch_id)
        self.stmt_patches.append(
            StatementPatch(
                id=patch_id,
                old=rf"= \{{{padding_width}'h0, (.*?)\}};",
                new=r"= $signed(\1);",
                reason="I32 assign",
            )
        )

        return ir_result

    # Insert source code comment before statements without direct IR mapping.
    def __comment_stmt_code(self, stmt: ast.stmt, marker_op: Any) -> None:
        assert isinstance(stmt, ast.stmt)
        if self.need_stmt_comment:
            code_lines = self.__stmt_code_lines(stmt)
            with IR.InsertionPoint(marker_op):
                ir_sv_comment_code(code_lines)
        with IR.InsertionPoint(marker_op):
            for patch in self.stmt_patches:
                ir_sv_comment_line(patch.render())
        marker_op.operation.erase()
        self.need_stmt_comment = False
        self.stmt_patches.clear()

    def __stmt_code_lines(self, stmt: ast.stmt) -> list[str]:
        assert isinstance(stmt, ast.stmt)
        assert isinstance(self.func_info, FuncCodeInfo)
        start = stmt.lineno - 1
        end = stmt.end_lineno
        assert isinstance(end, int) and end <= len(self.func_info.code_lines)
        return self.func_info.code_lines[start:end]

    @parsing
    def parse_comb_block(self, block_func: Callable) -> None:
        assert callable(block_func)
        assert isinstance(self.func_info, FuncCodeInfo)
        tree = self.func_info.ast_root
        assert isinstance(tree, ast.Module)
        assert len(tree.body) == 1
        assert isinstance(tree.body[0], ast.FunctionDef)
        func = tree.body[0]
        assert func.name == block_func.__name__

        # Check arguments
        n_args = len(func.args.args)
        if n_args != 1:
            raise SRSyntaxError(
                func,
                "@comb block must take exactly one 'self' argument.",
            )
        if func.args.vararg or func.args.kwonlyargs:
            raise SRSyntaxError(
                func, "@comb block cannot use *args or **kwargs."
            )
        if len(func.args.defaults) == n_args:
            raise SRSyntaxError(
                func.args.defaults[0],
                "'self' in @comb block cannot have a default value.",
            )
        self.arg_self = func.args.args[0].arg

        # Python symbols
        assert not block_func.__closure__
        self.globals = block_func.__globals__
        self.locals = {}
        self.loop_vars = {}

        # Create always_comb block
        always_comb = sv.alwayscomb()
        always_comb.regions[0].blocks.append()
        with IR.InsertionPoint(always_comb.regions[0].blocks[0]):
            self.__parse_body(func.body)

    def __parse_body(self, body: list[ast.stmt]) -> None:
        for stmt in body:
            # Prepare context
            self.need_stmt_comment = False
            self.saved_stmt_patches = self.stmt_patches
            self.stmt_patches = []
            self.expr_ctx_stack = [ExprContext()]
            self.stmt_deps = sr.Dependency()

            # Parse statement
            marker_op = ir_sv_force_newline()
            self.visit(stmt)
            self.__comment_stmt_code(stmt, marker_op)

            # Update dependency
            deps = self.body_deps
            self.stmt_deps.reads -= deps.writes
            deps.reads |= self.stmt_deps.reads
            deps.writes |= self.stmt_deps.writes

            # Restore context
            self.stmt_patches = self.saved_stmt_patches

    @parsing
    def parse_seq_block(
        self, block_func: Callable, edges: sr.Sensitivity
    ) -> None:
        assert callable(block_func)
        assert isinstance(self.func_info, FuncCodeInfo)
        tree = self.func_info.ast_root
        assert isinstance(tree, ast.Module)
        assert len(tree.body) == 1
        assert isinstance(tree.body[0], ast.FunctionDef)
        func = tree.body[0]
        assert func.name == block_func.__name__

        # Parse edge arguments
        n_args = len(func.args.args)
        if n_args < 1:
            raise SRSyntaxError(
                func,
                "@seq block must have a 'self' argument.",
            )
        if n_args > 3:
            raise SRSyntaxError(
                func,
                "@seq block must have at most 3 arguments: "
                "self, posedge, negedge.",
            )
        if func.args.vararg or func.args.kwonlyargs:
            raise SRSyntaxError(
                func, "@seq block cannot use *args or **kwargs."
            )
        if len(func.args.defaults) == n_args:
            raise SRSyntaxError(
                func.args.defaults[0],
                "'self' in @seq block cannot have a default value.",
            )
        self.arg_self = func.args.args[0].arg
        if self.arg_self in ("posedge", "negedge"):
            raise SRSyntaxError(
                func.args.args[0],
                "@seq block the first argument must be 'self'.",
            )
        pos_edges, neg_edges = self.__parse_edge_args(
            func.args.args[1:], func.args.defaults
        )
        if not pos_edges and not neg_edges:
            raise SRSyntaxError(
                func,
                "@seq block requires at least one edge argument "
                "(posedge=..., negedge=...)."
                "\n- Use Module, which provides an implicit clock.",
            )
        edges.pos_edges = pos_edges
        edges.neg_edges = neg_edges
        deps = self.body_deps
        deps.reads |= set(pos_edges + neg_edges)

        # Python symbols
        assert not block_func.__closure__
        self.globals = block_func.__globals__
        self.locals = {}
        self.loop_vars = {}

        # EventControl attributes
        AtPosEdge = ir_i32_attr(0)
        AtNegEdge = ir_i32_attr(1)

        # Prepare events ArrayAttr and clocks for sv.AlwaysOp
        events = [AtPosEdge for _ in pos_edges]
        events += [AtNegEdge for _ in neg_edges]
        clocks = [ir_get_module_input(self.module_ir, c) for c in pos_edges]
        clocks += [ir_get_module_input(self.module_ir, c) for c in neg_edges]
        assert all(isinstance(c, IR.BlockArgument) for c in clocks)
        events_attr = IR.ArrayAttr.get(events)

        # Create always block
        always_block = sv.always(events_attr, clocks)
        always_block.regions[0].blocks.append()
        with IR.InsertionPoint(always_block.regions[0].blocks[0]):
            self.__parse_body(func.body)

    def __parse_edge_args(
        self, args: list[ast.arg], defaults: list[ast.expr]
    ) -> tuple[list[str], list[str]]:
        # Find posedge and negedge arguments
        posedge_arg_idx = -1
        negedge_arg_idx = -1
        for i, arg in enumerate(args):
            if arg.arg not in ("posedge", "negedge"):
                pos = "second" if i == 0 else "third"
                raise SRSyntaxError(
                    arg,
                    f"@seq block the {pos} argument should be "
                    "'posedge' or 'negedge'.",
                )
            if arg.arg == "posedge":
                assert posedge_arg_idx < 0
                posedge_arg_idx = i
            if arg.arg == "negedge":
                assert negedge_arg_idx < 0
                negedge_arg_idx = i
        n_defaults = len(defaults)
        if n_defaults != len(args):
            assert n_defaults < len(args)
            edge = args[0].arg
            raise SRSyntaxError(
                args[0],
                f"Argument '{edge}' must be a signal or signal tuple.",
            )

        # Parse edge arguments
        pos_edges = []
        neg_edges = []
        if posedge_arg_idx >= 0:
            value = defaults[posedge_arg_idx]
            port_names = self.__parse_edge_signals(
                value, self.module_obj._auto_pos_edges, "posedge"
            )
            assert port_names
            pos_edges = port_names
        if negedge_arg_idx >= 0:
            value = defaults[negedge_arg_idx]
            port_names = self.__parse_edge_signals(
                value, self.module_obj._auto_neg_edges, "negedge"
            )
            assert port_names
            neg_edges = port_names

        # Add auto edges to the final edge lists
        pos_edges = list(self.module_obj._auto_pos_edges) + pos_edges
        neg_edges = list(self.module_obj._auto_neg_edges) + neg_edges

        return pos_edges, neg_edges

    def __parse_edge_signals(
        self, node: ast.expr, auto_edges: Sequence[str], edge_type: str
    ) -> list[str]:
        FIX_EDGE = (
            f'Use {edge_type}="<signal>" or '
            f'{edge_type}=("<signal1>", "<signal2>").'
        )

        if not isinstance(node, (ast.Constant, ast.Tuple)):
            raise SRSyntaxError(
                node,
                f"Argument '{edge_type}' must be a string or tuple of strings."
                f"\n- {FIX_EDGE}",
            )

        # edge = str
        if isinstance(node, ast.Constant):
            if not isinstance(node.value, str):
                raise SRSyntaxError(
                    node,
                    f"Argument '{edge_type}' must be a string or "
                    "tuple of strings."
                    f"\n- {FIX_EDGE}",
                )
            if not node.value:
                raise SRSyntaxError(
                    node,
                    f"Argument '{edge_type}' cannot be an empty string."
                    f"\n- {FIX_EDGE}",
                )
            port_name = self.__parse_edge_port(node)
            if port_name in auto_edges:
                raise SRSyntaxError(
                    node,
                    f"Signal '{port_name}' is already an automatic edge.",
                )
            return [port_name]

        # edge = tuple[str]
        assert isinstance(node, ast.Tuple)
        if not node.elts:
            raise SRSyntaxError(
                node,
                f"Argument '{edge_type}' cannot be an empty tuple."
                f"\n- {FIX_EDGE}",
            )
        port_names = []
        for p in node.elts:
            if not (isinstance(p, ast.Constant) and isinstance(p.value, str)):
                raise SRSyntaxError(
                    p,
                    f"Argument '{edge_type}' must be a string or "
                    "tuple of strings."
                    f"\n- {FIX_EDGE}",
                )
            port_name = self.__parse_edge_port(p)
            if port_name in auto_edges:
                raise SRSyntaxError(
                    p,
                    f"Signal '{port_name}' is already an automatic edge.",
                )
            if port_name in port_names:
                raise SRSyntaxError(
                    p,
                    f"Signal '{port_name}' appears multiple times "
                    f"in {edge_type} tuple.",
                )
            port_names.append(port_name)
        return port_names

    def __parse_edge_port(self, node: ast.Constant) -> str:
        assert isinstance(node.value, str)
        port_name = node.value
        module_class = self.module_obj.__class__.__name__
        if not hasattr(self.module_obj, port_name):
            raise SRSyntaxError(
                node,
                f"Signal '{port_name}' not found in module {module_class}.",
            )
        port = getattr(self.module_obj, port_name, None)
        if not isinstance(port, sr.Signal):
            raise SRSyntaxError(
                node,
                f"In module {module_class}, '{port_name}' is not a signal.",
            )
        if not port.is_scalar_input:
            raise SRSyntaxError(
                node,
                f"Clock/reset signal '{port_name}' must be "
                "a 1-bit input port.",
            )
        return port_name

    # Class and function definition
    #
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        raise SRSyntaxError(
            node, "Nested functions are not supported in behavioral blocks."
        )

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        raise SRSyntaxError(
            node, "Nested classes are not supported in behavioral blocks."
        )

    # Statements
    #
    def visit_Assign(self, node: ast.Assign) -> None:
        func_name = self.func_info.func.__qualname__
        if self.is_seq:
            raise SRSyntaxError(
                node,
                f"Wrong assignment in @seq {func_name}()."
                "\n- Use <<= (non-blocking assignment) in @seq block.",
            )
        else:
            raise SRSyntaxError(
                node,
                f"Wrong assignment in @comb {func_name}()."
                "\n- Use /= (blocking assignment) in @comb block.",
            )

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        func_name = self.func_info.func.__qualname__
        if self.is_seq and not isinstance(node.op, ast.LShift):
            raise SRSyntaxError(
                node,
                f"Wrong assignment in @seq {func_name}()."
                "\n- Use <<= (non-blocking assignment) in @seq block.",
            )
        if not self.is_seq and not isinstance(node.op, ast.Div):
            raise SRSyntaxError(
                node,
                f"Wrong assignment in @comb {func_name}()."
                "\n- Use /= (blocking assignment) in @comb block.",
            )

        # Parse LHS
        with self.expr_context(at_lhs=True, connecting=False):
            lhs_ir = self.visit(node.target)
        assert lhs_ir is not None, "UNIMPLEMENTED"
        assert not isinstance(lhs_ir, int)  # illegal in Python
        lhs_width, lhs_type = ir_width_and_type(lhs_ir)

        # Verify targets are signal driven
        self.__verify_single_driven(node.target, self.stmt_deps.writes)

        # Parse RHS
        with self.expr_context(at_lhs=False, connecting=False):
            rhs = self.visit(node.value)
        if isinstance(rhs, int):
            rhs_ir = self.__int_constant(node.value, lhs_type, rhs)
        else:
            rhs_ir = rhs
        assert isinstance(rhs_ir, IR.Value)
        rhs_width, rhs_type = ir_width_and_type(rhs_ir)

        # LHS enum requires an exact type match; RHS enum only requires width
        # matching, as enum values can be assigned to non-enum types.
        if ir_is_enum_type(lhs_type):
            if lhs_type != rhs_type:
                raise SRSyntaxError(
                    node,
                    "Enum assignment requires the same enum type.",
                )

        # Check parameterized width
        if self.__param_width_types_mismatch(lhs_type, rhs_type):
            raise SRSyntaxError(
                node,
                f"Parameterized width mismatch in assignment."
                f"\n- {FIX_PARAM_WIDTH}",
            )

        # Truncate forced i32 operand
        if self.is_forced_i32_expr(rhs_ir):
            assert rhs_width == 32
            rhs_ir = self.__cast_i32_in_assign(rhs_ir, lhs_width)
            rhs_width = lhs_width

        # Check operand widths
        op = "<<=" if self.is_seq else "/="
        if lhs_width != rhs_width:
            raise SRSyntaxError(
                node,
                f"Width mismatch: Bits{lhs_width} {op} Bits{rhs_width}"
                f"\n- {FIX_WIDTH}",
            )

        # Create IR operation
        if isinstance(lhs_ir, ConcatLHS):
            self.__assign_concat(lhs_ir, rhs_ir, op)
        else:
            ir_assign_op(lhs_ir, rhs_ir, op)

    def __verify_single_driven(
        self, target_node: ast.AST, writes: set[str]
    ) -> None:
        assert writes
        for signal in writes:
            if signal in self.conn_writes:
                conn = self.conn_writes[signal]
                assert isinstance(conn, sr.Behavior)
                assert conn.kind == sr.Behavior.Kind.CONNECTION
                func = conn.func_name
                raise SRSyntaxError(
                    target_node,
                    f"Signal '{signal}' has been driven by @= in {func}().",
                )
            if signal in self.comb_writes:
                block = self.comb_writes[signal]
                assert isinstance(block, sr.Behavior)
                assert block.kind == sr.Behavior.Kind.COMB_BLOCK
                func = block.func_name
                raise SRSyntaxError(
                    target_node,
                    f"Signal '{signal}' has been driven by /= in {func}().",
                )
            if signal in self.seq_writes:
                block = self.seq_writes[signal]
                assert isinstance(block, sr.Behavior)
                assert block.kind == sr.Behavior.Kind.SEQ_BLOCK
                func = block.func_name
                raise SRSyntaxError(
                    target_node,
                    f"Signal '{signal}' has been driven by <<= in {func}().",
                )

    def __assign_concat(self, lhs: ConcatLHS, rhs: IR.Value, op: str) -> None:
        # Cast RHS type if necessary.
        lhs_type = ir_integer_type(lhs.width)
        rhs_type = ir_value_type(rhs)
        if rhs_type != lhs_type:
            rhs = hw.bitcast(lhs_type, rhs)
        assert isinstance(rhs, IR.Value)

        # NOTE: For compatibility with backends that don't support LHS
        # concatenation (e.g., certain synthesis tools), a fallback method
        # with individual part assignment is preserved below:
        #
        # Assign each part
        # pos = lhs.width
        # for part_lhs, width in lhs.parts:
        #     pos -= width
        #     part_rhs_ir = ir_extract_op(rhs, pos, width)
        #     part_rhs = ir_rvalue(part_rhs_ir)
        #     if isinstance(part_lhs, ConcatLHS):
        #         self.__assign_concat(part_lhs, part_rhs, op)
        #     else:
        #         ir_assign_op(part_lhs, part_rhs, op)
        # assert pos == 0

        # Currently, we use sv.verbatim to emit the concatenation assignment
        # directly.

        # Emit the LHS concatenation assignment as-is.
        assert op in ("@=", "/=", "<<=")
        if op == "@=":
            sv.verbatim("assign {{0}} = {{1}};", [lhs.rvalue, rhs])
        elif op == "/=":
            sv.verbatim("{{0}} = {{1}};", [lhs.rvalue, rhs])
        elif op == "<<=":
            sv.verbatim("{{0}} <= {{1}};", [lhs.rvalue, rhs])

    def visit_If(self, node: ast.If) -> None:
        # Parse condition
        with self.expr_context(at_lhs=False):
            condition = self.visit(node.test)
        if isinstance(condition, int):
            condition_ir = self.__int_constant(node.test, 1, bool(condition))
        else:
            cond_bool = ir_bool_bit_op(condition, self.int_registry)
            condition_ir = ir_rvalue(cond_bool)
        assert isinstance(condition_ir, IR.Value)
        cond_deps = self.stmt_deps
        assert not cond_deps.writes

        # Create sv.IfOp operation
        if_op = sv.IfOp(condition_ir)

        # Create then-body
        assert node.body
        then_deps = sr.Dependency()
        self.body_deps_stack.append(then_deps)
        if_op.thenRegion.blocks.append()
        with IR.InsertionPoint(if_op.thenRegion.blocks[0]):
            self.__parse_body(node.body)
        self.body_deps_stack.pop()

        # Create else-body
        else_deps = sr.Dependency()
        if node.orelse:
            self.body_deps_stack.append(else_deps)
            if_op.elseRegion.blocks.append()
            with IR.InsertionPoint(if_op.elseRegion.blocks[0]):
                self.__parse_body(node.orelse)
            self.body_deps_stack.pop()

        # Update dependency
        assert self.stmt_deps is not cond_deps
        self.stmt_deps.reads = (
            cond_deps.reads | then_deps.reads | else_deps.reads
        )
        self.stmt_deps.writes = then_deps.writes | else_deps.writes

    def visit_Match(self, node: ast.Match) -> None:
        # CaseStmtType attributes
        CaseStmt = ir_i32_attr(0)
        # CaseXStmt = ir_enum_attr(1)
        CaseZStmt = ir_i32_attr(2)

        # ValidationQualifierTypeEnum attributes
        #
        # SVStatements.td: ValidationQualifierTypeEnum.genSpecializedAttr = 0
        # => No Python binding generated
        # ValidationQualifierTypeAttr: EnumAttr, not I32EnumAttr
        # => Cannot use ir_enum_attr()
        # Use IR.Attribute.parse() to create these enumeration attributes.
        def _validation_qualifier_attr(name: str) -> IR.Attribute:
            return IR.Attribute.parse(f"#sv<validation_qualifier {name}>")

        ValidationQualifierPlain = _validation_qualifier_attr("plain")
        ValidationQualifierUnique = _validation_qualifier_attr("unique")
        # ValidationQualifierUnique0 = _validation_qualifier_attr("unique0")
        # ValidationQualifierPriority = _validation_qualifier_attr('priority')

        # Parse and check subject.
        with self.expr_context(at_lhs=False):
            subject_ir = self.visit(node.subject)
        if isinstance(subject_ir, int) or self.is_constant_expr(subject_ir):
            raise SRSyntaxError(
                node.subject, "Match subject cannot be a constant."
            )
        assert isinstance(subject_ir, IR.Value)
        if ir_is_result_of(subject_ir, "hw.enum.constant"):
            raise SRSyntaxError(
                node.subject, "Match subject cannot be an enum constant."
            )
        # TODO match loop-var, .W, i32 expr
        assert not self.is_forced_i32_expr(subject_ir), "UNIMPLEMENTED"
        subject_width, subject_type = ir_width_and_type(subject_ir)
        assert not ir_is_param_int_type(subject_type), "UNIMPLEMENTED"
        all_deps = self.stmt_deps
        assert not all_deps.writes

        # Parse patterns.
        if ir_is_enum_type(subject_type):
            patterns = self.__parse_enum_patterns(node, subject_ir)
            assert len(patterns) == len(node.cases)
            style = CaseStmt
            # Use unique case to enforce complete coverage or default.
            qualifier = ValidationQualifierUnique
            self.__verify_enum_patterns(node, subject_ir, patterns)
        else:
            patterns = self.__parse_bit_patterns(node, subject_width)
            assert len(patterns) == len(node.cases)
            has_wildcard = any(isinstance(p, BitPat) for p in patterns)
            if has_wildcard:
                style = CaseZStmt
                # Use plain casez, let synthesis tools decide priority.
                qualifier = ValidationQualifierPlain
            else:
                style = CaseStmt
                # Use unique case to enforce complete coverage or default.
                qualifier = ValidationQualifierUnique
                self.__verify_bit_patterns(node, subject_width, patterns)

        # Create sv.CaseOp operation.
        n_regions = len(node.cases)
        pattern_attrs = [
            self.__pattern_attr(p, subject_width) for p in patterns
        ]
        case_op = sv.CaseOp(
            cond=subject_ir,
            caseValues=[],  # for SSA analysis only; used by lowering passes.
            casePatterns=pattern_attrs,
            num_caseRegions=n_regions,
            caseStyle=style,
            validationQualifier=qualifier,
        )
        for region in case_op.regions:
            region.blocks.append()

        # Parse case bodies.
        for i, case in enumerate(node.cases):
            assert isinstance(case, ast.match_case)
            assert case.body
            case_block = case_op.regions[i].blocks[0]
            body_deps = sr.Dependency()
            self.body_deps_stack.append(body_deps)
            with IR.InsertionPoint(case_block):
                pattern = patterns[i]
                if isinstance(pattern, CaseDefault) and pattern.explicit_empty:
                    ir_sv_comment_line(
                        "Empty default for unique case completeness"
                    )
                self.__parse_body(case.body)
            self.body_deps_stack.pop()

            # Update dependency.
            assert self.stmt_deps is not all_deps
            all_deps.reads |= body_deps.reads
            all_deps.writes |= body_deps.writes
        self.stmt_deps = all_deps

    def __parse_enum_patterns(
        self, node: ast.Match, subject_ir: IR.Value
    ) -> list[IR.Attribute | CaseDefault]:
        subject_type = ir_inner_value_type(subject_ir)
        enum_name = ir_alias_type_name(subject_ir)
        patterns = []
        for item in node.cases:
            assert isinstance(item, ast.match_case)
            if item.guard is not None:
                raise SRSyntaxError(
                    item.guard,
                    "Guards in match cases are not supported.",
                )

            pattern_ir = self.visit(item.pattern)
            if isinstance(pattern_ir, IR.Value):
                if not ir_is_result_of(pattern_ir, "hw.enum.constant"):
                    raise SRSyntaxError(
                        item.pattern,
                        "Case pattern must be a constant of "
                        f"enum '{enum_name}'.",
                    )
                pattern_type = ir_inner_value_type(pattern_ir)
                if pattern_type != subject_type:
                    raise SRSyntaxError(
                        item.pattern,
                        "Case pattern type does not match "
                        f"the subject enum '{enum_name}'.",
                    )
                assert isinstance(pattern_ir.owner, IR.Operation)
                pattern_op = pattern_ir.owner.opview
                assert isinstance(pattern_op, hw.EnumConstantOp)
                pattern = pattern_op.field  # type: ignore
            elif isinstance(pattern_ir, CaseDefault):
                assert item.body
                pattern = pattern_ir
                if isinstance(item.body[0], ast.Pass):
                    if len(item.body) > 1:
                        raise SRSyntaxError(
                            item.body[0],
                            "'pass' indicates an empty default case, "
                            "but another statement follows.",
                        )
                    pattern.explicit_empty = True
            else:
                # Unsupported pattern types: MatchClass, MatchSingleton, etc.
                raise SRSyntaxError(
                    item.pattern,
                    f"Case pattern must be a constant of enum '{enum_name}'."
                    f"\n- {FIX_DEFAULT}",
                )
            patterns.append(pattern)
        return patterns

    def __verify_enum_patterns(
        self,
        node: ast.Match,
        subject_ir: IR.Value,
        patterns: list[IR.Attribute | CaseDefault],
    ) -> None:
        subject_type = ir_inner_value_type(subject_ir)
        has_default = False

        # Check uniqueness and find default.
        for i, pattern in enumerate(patterns):
            pattern_node = node.cases[i].pattern

            if isinstance(pattern, CaseDefault):
                has_default = True
                assert i == len(patterns) - 1
                continue

            assert isinstance(pattern, IR.Attribute)
            field_name = ir_enum_field_name(pattern)
            if pattern in patterns[:i]:
                raise SRSyntaxError(
                    pattern_node,
                    f"Duplicate pattern '{field_name}' in match statement.",
                )

        # Check completeness.
        if has_default:
            return
        width = ir_type_width(subject_type)
        n_all = 1 << width
        n_cases = len(patterns)
        if n_cases < n_all:
            enum_name = ir_alias_type_name(subject_ir)
            raise SRSyntaxError(
                node.subject,
                "Match statement must cover all cases for "
                f"{width}-bit enum '{enum_name}'."
                f"\n- Missing {n_all - n_cases} patterns."
                f"\n- {FIX_DEFAULT}",
            )

    def __parse_bit_patterns(
        self, node: ast.Match, width: int
    ) -> list[int | BitPat | CaseDefault]:
        assert width > 0
        patterns = []
        for item in node.cases:
            assert isinstance(item, ast.match_case)
            if item.guard is not None:
                raise SRSyntaxError(
                    item.guard,
                    "Guards in match cases are not supported.",
                )

            pattern = self.visit(item.pattern)
            if isinstance(pattern, int):
                try:
                    Bits(width, pattern)
                except ValueError as e:
                    raise SRSyntaxError(item.pattern, f"{e}\n- {FIX_WIDTH}")
            elif isinstance(pattern, str):
                try:
                    pattern = BitPat(pattern)
                except ValueError as e:
                    raise SRSyntaxError(item.pattern, str(e))
                if pattern.nbits != width:
                    raise SRSyntaxError(
                        item.pattern,
                        f"Case pattern width mismatch: "
                        f"expected {width}, got {pattern.nbits}.",
                    )
            elif isinstance(pattern, CaseDefault):
                assert item.body
                if isinstance(item.body[0], ast.Pass):
                    if len(item.body) > 1:
                        raise SRSyntaxError(
                            item.body[0],
                            "'pass' indicates an empty default case, "
                            "but another statement follows.",
                        )
                    pattern.explicit_empty = True
            else:
                # Unsupported pattern types: MatchClass, MatchSingleton, etc.
                raise SRSyntaxError(
                    item.pattern,
                    "Case pattern must be an integer or a bit pattern string."
                    f"\n- {FIX_DEFAULT}",
                )
            patterns.append(pattern)
        return patterns

    def __verify_bit_patterns(
        self,
        node: ast.Match,
        width: int,
        patterns: list[int | BitPat | CaseDefault],
    ) -> None:
        seen_values = set()
        has_default = False

        # Check uniqueness and find default.
        for i, pattern in enumerate(patterns):
            pattern_node = node.cases[i].pattern

            if isinstance(pattern, CaseDefault):
                has_default = True
                assert i == len(patterns) - 1
                continue

            assert isinstance(pattern, int)
            if pattern in seen_values:
                raise SRSyntaxError(
                    pattern_node,
                    f"Duplicate pattern {pattern} in match statement.",
                )
            seen_values.add(pattern)

        # Check completeness.
        if has_default:
            return
        n_all = 1 << width
        n_cases = len(seen_values)
        if n_cases < n_all:
            missing_values = [v for v in range(n_all) if v not in seen_values]
            missing = ", ".join(str(v) for v in missing_values[:3])
            if len(missing_values) > 3:
                missing += ", ..."
            raise SRSyntaxError(
                node.subject,
                f"Match statement must cover all cases for {width}-bit value."
                f"\n- Missing {n_all - n_cases} patterns: {missing}"
                f"\n- {FIX_DEFAULT}",
            )

    def __pattern_attr(
        self, pattern: int | BitPat | IR.Attribute | CaseDefault, width: int
    ) -> IR.Attribute:
        assert isinstance(pattern, (int, BitPat, IR.Attribute, CaseDefault))
        match pattern:
            case int():
                bits = Bits(width, pattern)
                return ir_case_pattern_attr(bits.pattern())
            case BitPat():
                assert pattern.nbits == width
                return ir_case_pattern_attr(pattern.pattern())
            case IR.Attribute():
                # Attribute #hw.enum.field
                return pattern
            case CaseDefault():
                return ir_case_pattern_attr("")

    def visit_MatchAs(self, node: ast.MatchAs) -> CaseDefault:
        if node.pattern is not None or node.name is not None:
            raise SRSyntaxError(
                node,
                "Variable capture in match patterns is not supported."
                f"\n- {FIX_DEFAULT}",
            )
        return CaseDefault()

    def visit_MatchValue(self, node: ast.MatchValue) -> Any:
        value = self.visit(node.value)
        # Check the value in __parse_enum|bit_patterns().
        return value

    def visit_For(self, node: ast.For) -> None:
        if node.orelse:
            raise SRSyntaxError(
                node.orelse[0],
                "For-else is not supported in behavioral blocks.",
            )

        # Parse loop variable.
        if not isinstance(node.target, ast.Name):
            raise SRSyntaxError(
                node.target,
                "For loop variable must be a simple identifier.",
            )
        loop_var_name = node.target.id
        try:
            var = self.visit(node.target)
        except Exception:
            var = None
        if var is not None:
            raise SRSyntaxError(
                node.target,
                f"Loop variable '{loop_var_name}' conflicts with "
                "an existing symbol.",
            )

        # Parse iteration range.
        with self.expr_context(at_lhs=False):
            loop_range = self.visit(node.iter)
            if not isinstance(loop_range, LoopRange):
                raise SRSyntaxError(
                    node.iter,
                    "For loop must iterate over "
                    "range([lower, ]upper[, step]).",
                )

        # Create sv.ForOp operation.
        for_op = sv.ForOp(
            loop_range.start_ir,
            loop_range.stop_ir,
            loop_range.step_ir,
            inductionVarName=loop_var_name,
        )

        # Create loop body.
        assert node.body
        loop_var_type = loop_range.start_ir.type
        for_op.body.blocks.append(loop_var_type)  # Arg0 type for loop var
        for_block = for_op.body.blocks[0]
        loop_var = for_block.arguments[0]
        assert isinstance(loop_var, IR.BlockArgument)
        self.loop_vars[loop_var_name] = LoopVar(loop_var_name, loop_var)
        self.add_forced_i32_expr(loop_var, ForcedI32Type.LOOP_VAR)
        with IR.InsertionPoint(for_block):
            self.__parse_body(node.body)
        self.loop_vars.pop(loop_var_name)

    def visit_Break(self, node: ast.Break) -> None:
        raise SRSyntaxError(
            node,
            "Break statement is not supported in for loops "
            "within behavioral blocks.",
        )

    def visit_Continue(self, node: ast.Continue) -> None:
        raise SRSyntaxError(
            node,
            "Continue statement is not supported in for loops "
            "within behavioral blocks.",
        )

    # Expression: operands
    #
    def __int_constant(
        self, node: ast.AST, int_type: int | IR.Type | ConcatLHS, value: int
    ) -> IR.Value:
        if isinstance(int_type, ConcatLHS):
            int_type = int_type.width
        assert isinstance(int_type, (IR.Type, int)) and isinstance(value, int)

        # Parameterized width integers
        if isinstance(int_type, IR.Type) and ir_is_param_int_type(int_type):
            # No value check for parameterized width integers.
            ir_result = ir_constant_op(int_type, value, self.int_registry)
            assert isinstance(ir_result, IR.Value)
            return ir_rvalue(ir_result)

        # Check value fits in the width.
        if isinstance(int_type, int):
            width = int_type
        else:
            width = ir_type_width(int_type)
        assert width > 0
        try:
            bits = Bits(width, value)
        except ValueError as e:
            raise SRSyntaxError(node, f"{e}\n- {FIX_WIDTH}")

        # Create IR operation.
        ir_result = ir_constant_op(width, value)
        assert isinstance(ir_result, IR.Value)

        # Register constant expression.
        self.add_constant_expr(ir_result, bits)

        return ir_rvalue(ir_result)

    def visit_Constant(self, node: ast.Constant) -> int | str:
        if self.at_lhs:
            raise SRSyntaxError(node, "Cannot assign to a constant.")
        if isinstance(node.value, int):
            return node.value
        if isinstance(node.value, str):
            if self.__parent_is(ast.MatchValue):
                return node.value
            raise SRSyntaxError(
                node, "String constants are only allowed in match patterns."
            )
        const_type = type(node.value).__name__
        raise SRSyntaxError(
            node,
            f"Unsupported constant type '{const_type}' in behavioral blocks.",
        )

    def __parent_is(self, node_type: type[ast.AST]) -> bool:
        if len(self.node_ast_stack) < 2:
            return False
        parent = self.node_ast_stack[-2]
        return isinstance(parent, node_type)

    def visit_Name(self, node: ast.Name) -> Any:
        name = node.id
        assert isinstance(name, str)

        # Module's self argument
        if self.arg_self and name == self.arg_self:
            return self.module_obj

        # Loop variable
        if name in self.loop_vars:
            loop_var = self.loop_vars[name]
            return loop_var.var

        # Local variable
        if name in self.locals:
            return self.__local_var(node)

        # Global constant
        if name in self.globals:
            if constant_ir := self.__global_constant(node):
                return constant_ir

        # Lookup name in locals, globals, or builtins
        obj = self.__lookup_name(name)

        # Bits subclasses
        if isinstance(obj, type) and issubclass(obj, Bits):
            return obj

        # EnumBase subclasses
        if isinstance(obj, type) and issubclass(obj, sr.EnumBase):
            return obj

        # SPYRE functions
        if obj in SPYRE_SYMBOLS:
            return obj

        raise SRSyntaxError(node, f"Undefined symbol '{name}'.")

    def __local_var(self, node: ast.Name) -> Any:
        name = node.id
        assert isinstance(name, str)
        obj = self.locals[name]
        if obj is self.module_obj:
            # 'self' in locals
            return self.module_obj
        assert False, "UNIMPLEMENTED"

    def __global_constant(self, node: ast.Name) -> IR.Value | None:
        name = node.id
        assert isinstance(name, str)
        obj = self.globals[name]
        if not isinstance(obj, (int, Bits)):
            return None
        obj_value = obj if isinstance(obj, Bits) else Bits(32, int(obj))

        # Disallow assigning to global constants.
        if self.at_lhs:
            type_name = "integer" if isinstance(obj, int) else "Bits"
            raise SRSyntaxError(
                node, f"Cannot assign to {type_name} constant '{name}'."
            )

        # SPYRE Bits constant，FALSE/TRUE/...
        if name in SPYRE_CONSTANT_NAMES:
            assert isinstance(obj, Bits)
            ir_result = ir_constant_op(obj.nbits, obj.unsigned)
            self.add_constant_expr(ir_result, obj)
            return ir_rvalue(ir_result)

        # Local parameter
        if name in self.module_symbols:
            ir_result = self.get_symbol(name)
            param_value = self.constant_expr_value(ir_result)
            assert param_value == obj_value
            return ir_rvalue(ir_result)

        # Create localparam for a global constant
        if isinstance(obj, int):
            # The integer value may be negative. Do not use ir_i32_attr().
            int_attr = IR.IntegerAttr.get(ir_i32_type(), obj)
            forced_i32_param = True
        else:
            assert isinstance(obj, Bits)
            int_attr = ir_integer_attr(obj.nbits, obj.unsigned)
            forced_i32_param = False
        with self.localparam_ip:
            if isinstance(obj, int) and obj < 0:
                # Patch: localparam [31:0] name = unsigned; --> ...= signed;
                patch = StatementPatch(
                    id=self.next_patch_id(),
                    old=rf" {name} = \d+;",
                    new=rf" {name} = {obj};",
                    reason="I32 signed",
                )
                ir_sv_comment_line(patch.render())
            ir_result = sv.localparam(int_attr, name)
            assert isinstance(ir_result, IR.Value)

        # Register constant and forced i32 expression.
        self.add_symbol(name, ir_result)
        self.add_constant_expr(ir_result, obj_value)
        if forced_i32_param:
            self.add_forced_i32_expr(ir_result, ForcedI32Type.LOCAL_PARAM)

        return ir_rvalue(ir_result)

    def __lookup_name(self, name: str) -> Any:
        if name in self.locals:
            return self.locals[name]
        if name in self.globals:
            return self.globals[name]
        assert isinstance(__builtins__, dict)
        if name in __builtins__:
            return __builtins__[name]
        return None

    def visit_Attribute(self, node: ast.Attribute) -> Any:
        # Parse base.
        base = self.visit(node.value)

        # Resolve attribute.
        assert isinstance(node.attr, str)
        if isinstance(base, sr.RawModule):
            # Submodule attribute
            if base is not self.module_obj:
                return self.__submodule_port(node, base)

            # Module attribute
            if not hasattr(base, node.attr):
                module_class = base.__class__.__name__
                raise SRSyntaxError(
                    node,
                    f"Attribute '{node.attr}' not found "
                    f"in module {module_class}.",
                )
            attr = getattr(base, node.attr)

            # Module parameter
            if isinstance(attr, sr.ModuleParam):
                module_param = self.module_obj.get_module_param(node.attr)
                return self.__parameter(node, module_param)

            # Local parameter
            if isinstance(attr, sr.LocalParam):
                return self.__localparam(node, attr)

            # Not CircuitObject
            if not isinstance(attr, sr.CircuitObject):
                raise SRSyntaxError(
                    node,
                    f"Type of attribute '{node.attr}' is not supported."
                    f"\n- {FIX_PARAM}",
                )
            assert attr.assembled and attr.name == node.attr
        elif isinstance(base, IR.Value) and self.is_forced_i32_expr(base):
            raise SRSyntaxError(
                node,
                f"No attribute '{node.attr}' for integer expressions.",
            )
        elif isinstance(base, SignedValue):
            # .S.ext()
            assert node.attr == "ext"
            assert not self.at_lhs  # Checked by .S property
            return BitsMethod(node.attr, base)
        elif isinstance(base, type) and issubclass(base, sr.EnumBase):
            # Enum member
            enum_name = base.__name__
            if node.attr not in base.enum_names():
                raise SRSyntaxError(
                    node,
                    f"Member '{node.attr}' not found in "
                    f"enum '{enum_name}'.",
                )
            type_ref = self.get_typedef(enum_name)
            ir_result = ir_enum_constant_op(type_ref, node.attr)
            return ir_result
        else:
            assert isinstance(base, (IR.Value, sv.LogicOp, sv.RegOp))

            # Bits property
            if node.attr in SPYRE_BITS_PROPERTIES:
                if self.at_lhs:
                    raise SRSyntaxError(
                        node, f"Cannot assign to property '{node.attr}'."
                    )
                if isinstance(base, sv.RegOp):
                    base_type = ir_inner_value_type(base)
                    assert isinstance(base_type, hwStructType)
                    base = self.__bitcast_packed_ir(base)
                assert isinstance(base, IR.Value)
                return self.__bits_property(node, base)

            # Bits method
            if node.attr in SPYRE_BITS_METHODS:
                if self.at_lhs:
                    raise SRSyntaxError(
                        node,
                        f"Cannot assign to result of method {node.attr}().",
                    )
                assert not isinstance(base, sv.LogicOp)  # only at LHS
                if isinstance(base, sv.RegOp):
                    base_type = ir_inner_value_type(base)
                    assert isinstance(base_type, hwStructType)
                    base = self.__bitcast_packed_ir(base)
                assert isinstance(base, IR.Value)
                return BitsMethod(node.attr, base)

            # Structure field
            base_type = ir_inner_value_type(base)
            if isinstance(base_type, hwStructType):
                return self.__struct_field(node, base, base_type)

            raise SRSyntaxError(
                node,
                f"Cannot access attribute '{node.attr}'.",
            )

        # Submodule instance
        if isinstance(attr, sr.RawModule):
            if not (
                len(self.node_ast_stack) >= 2
                and isinstance(self.node_ast_stack[-2], ast.Attribute)
            ):
                raise SRSyntaxError(
                    node, "Cannot use a submodule directly as operand."
                )
            return attr
        assert isinstance(attr, (sr.Signal, sr.SignalArray))

        # Track dependency.
        if self.at_lhs:
            self.stmt_deps.writes.add(node.attr)
        else:
            self.stmt_deps.reads.add(node.attr)

        # Input port
        if attr.is_input_port:
            if self.at_lhs:
                raise SRSyntaxError(
                    node, f"Cannot assign to input port '{node.attr}'."
                )
            attr_ir = ir_get_module_input(self.module_ir, node.attr)
            # Typedef logic
            if isinstance(attr, sr.Logic) and attr.is_typedef_logic:
                if attr.is_parameterized:
                    assert False, "UNIMPLEMENTED"
                return self.__bitcast_packed_ir(attr_ir)
            return attr_ir

        # Output port
        if attr.is_output_port:
            var_name = auto_module_output(node.attr)
            var_ir = self.get_symbol(var_name)
            assert isinstance(var_ir, (sv.LogicOp, sv.RegOp))
            if not self.at_lhs:
                # Typedef logic
                if isinstance(attr, sr.Logic) and attr.is_typedef_logic:
                    if attr.is_parameterized:
                        assert False, "UNIMPLEMENTED"
                    return self.__bitcast_packed_ir(var_ir)
            return self.__access_signal_ir(var_ir)

        # Variables
        attr_ir = self.get_symbol(node.attr)
        assert isinstance(attr_ir, (sv.LogicOp, sv.RegOp))

        # Packed structure
        if isinstance(attr, sr.PackedStruct):
            assert isinstance(attr_ir, sv.RegOp)
            if self.at_lhs or self.__parent_is(ast.Attribute):
                return attr_ir
            # For connection or assignment, delay bitcast until assignment.
            if len(self.node_ast_stack) < 2 or self.__parent_is(ast.AugAssign):
                return self.__access_signal_ir(attr_ir)
            return self.__bitcast_packed_ir(attr_ir)

        # Signal array
        if isinstance(attr, sr.SignalArray):
            if not self.__allow_array():
                raise SRSyntaxError(
                    node, "Unpacked arrays cannot be used without indexing."
                )
            assert ir_is_unpacked_array(attr_ir)
            return attr_ir

        # Typedef logic
        assert isinstance(attr, sr.Logic)
        if attr.is_typedef_logic:
            if self.at_lhs:
                return attr_ir
            if attr.is_parameterized:
                assert False, "UNIMPLEMENTED"
            # For connection or assignment, delay bitcast until assignment.
            if len(self.node_ast_stack) < 2 or self.__parent_is(ast.AugAssign):
                return self.__access_signal_ir(attr_ir)
            return self.__bitcast_packed_ir(attr_ir)

        return self.__access_signal_ir(attr_ir)

    def __parameter(
        self, node: ast.Attribute, module_param: sr.ModuleParam
    ) -> IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(
                node, f"Cannot assign to module parameter '{node.attr}'."
            )

        # Get instance parameter value.
        inst_param = self.module_obj.get_instance_param(node.attr)
        if isinstance(inst_param.param_value, int):
            param_value = Bits(32, inst_param.param_value)
            forced_i32_param = True
        else:
            assert isinstance(inst_param.param_value, Bits)
            param_value = inst_param.param_value
            forced_i32_param = False

        # Create IR operation.
        ir_result = ir_param_value_op(module_param)

        # Register constant expression and forced i32 expression.
        self.add_constant_expr(ir_result, param_value)
        if forced_i32_param:
            self.add_forced_i32_expr(ir_result, ForcedI32Type.MODULE_PARAM)

        return ir_result

    def __localparam(
        self, node: ast.Attribute, local_param: sr.LocalParam
    ) -> IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(
                node,
                f"Cannot assign to local parameter '{node.attr}'.",
            )

        # Get local parameter value.
        if isinstance(local_param.param_value, int):
            param_value = Bits(32, local_param.param_value)
            forced_i32_param = True
        else:
            assert isinstance(local_param.param_value, Bits)
            param_value = local_param.param_value
            forced_i32_param = False

        # Look up local parameter symbol and get result IR.
        localparam_ir = self.get_symbol(node.attr)
        assert isinstance(localparam_ir, sv.LocalParamOp)
        ir_result = localparam_ir.result
        assert isinstance(ir_result, IR.Value)

        # Register constant expression and forced i32 expression.
        self.add_constant_expr(ir_result, param_value)
        if forced_i32_param:
            self.add_forced_i32_expr(ir_result, ForcedI32Type.LOCAL_PARAM)

        return ir_result

    def __submodule_port(
        self, node: ast.Attribute, submodule: sr.RawModule
    ) -> IR.Value | sv.LogicOp | sv.RegOp:
        assert submodule.node.owner is self.module_node
        if not hasattr(submodule, node.attr):
            raise SRSyntaxError(
                node,
                f"Attribute '{node.attr}' not found in "
                f"submodule '{submodule.name}'.",
            )
        port = getattr(submodule, node.attr)
        if not (isinstance(port, sr.CircuitObject) and port.is_port):
            raise SRSyntaxError(
                node,
                f"Attribute '{node.attr}' in submodule '{submodule.name}' "
                "is not a port.",
            )
        assert port.assembled and port.name == node.attr

        # Track dependency
        port_name = f"{submodule.name}.{node.attr}"
        if self.at_lhs:
            self.stmt_deps.writes.add(port_name)
        else:
            self.stmt_deps.reads.add(port_name)

        # Check accessibility
        var_name = auto_inst_port(submodule.name, node.attr)
        if var_name not in self.module_symbols:
            raise SRSyntaxError(
                node,
                f"Cannot access connected submodule port '{port_name}'.",
            )
        assert not port.is_inout_port, "UNIMPLEMENTED"
        if port.is_input_port and not self.at_lhs:
            raise SRSyntaxError(
                node, f"Cannot read submodule input port '{port_name}'."
            )
        if port.is_output_port and self.at_lhs:
            raise SRSyntaxError(
                node,
                f"Cannot assign to submodule output port '{port_name}'.",
            )

        # Access auto port variable
        var_ir = self.get_symbol(var_name)
        assert isinstance(var_ir, (sv.LogicOp, sv.RegOp))
        return self.__access_signal_ir(var_ir)

    def __access_signal_ir(
        self, ir: IR.Value | sv.LogicOp | sv.RegOp
    ) -> IR.Value | sv.LogicOp | sv.RegOp:
        assert isinstance(ir, (IR.Value, sv.LogicOp, sv.RegOp))
        return ir if self.at_lhs else ir_rvalue(ir)

    def __bitcast_packed_ir(self, ir: IR.Value | sv.RegOp) -> IR.Value:
        assert not self.at_lhs
        assert isinstance(ir, (IR.Value, sv.RegOp))
        width = ir_width(ir)
        value = ir_rvalue(ir)
        cast_type = ir_integer_type(width)
        cast_value = hw.bitcast(cast_type, value)
        assert isinstance(cast_value, IR.Value)
        return cast_value

    def __bits_property(self, node: ast.Attribute, bits_ir: IR.Value) -> Any:
        assert isinstance(bits_ir, IR.Value)
        if node.attr == "S":
            if not self.__allow_signed():
                raise SRSyntaxError(
                    node,
                    "Signed value only allowed in comparison "
                    "or shift expressions.",
                )
            return SignedValue(bits_ir)
        if node.attr == "W":
            return self.__bits_width(bits_ir)
        if node.attr == "N":
            return self.__negation_call(bits_ir)
        if node.attr in SPYRE_BITS_REDUCE_PROPERTIES:
            return self.__reduce_property(node.attr, bits_ir)
        assert False, "UNIMPLEMENTED"

    def __allow_signed(self) -> bool:
        if len(self.node_ast_stack) < 2:
            return False
        parent = self.node_ast_stack[-2]
        if isinstance(parent, ast.Attribute):
            return parent.attr == "ext"
        if isinstance(parent, ast.BinOp):
            return isinstance(parent.op, (ast.LShift, ast.RShift))
        return isinstance(parent, ast.Compare)

    def __bits_width(self, bits_ir: IR.Value) -> IR.Value:
        assert isinstance(bits_ir, IR.Value)
        bits_width, bits_type = ir_width_and_type(bits_ir)
        if ir_is_param_int_type(bits_type):
            assert False, "UNIMPLEMENTED"
        ir_result = ir_sv_bits_call(bits_ir)
        self.add_constant_expr(ir_result, Bits(32, bits_width))
        self.add_forced_i32_expr(ir_result, ForcedI32Type.FUNCTION_RET)
        return ir_rvalue(ir_result)

    def __negation_call(self, bits_ir: IR.Value) -> IR.Value:
        assert isinstance(bits_ir, IR.Value)
        bits_type = ir_inner_value_type(bits_ir)
        width_result = ir_sv_bits_call(bits_ir)
        high_result = ir_sub_one_op(width_result)
        ir_result = self.__access_index_rhs(bits_ir, high_result, bits_type)
        return ir_rvalue(ir_result)

    def __reduce_property(self, op: str, bits_ir: IR.Value) -> IR.Value:
        assert isinstance(bits_ir, IR.Value)
        ir_func = {
            "AO": ir_reduce_and_op,
            "NZ": ir_reduce_or_op,
            "P": ir_reduce_xor_op,
            "Z": ir_reduce_nor_op,
        }.get(op)
        assert callable(ir_func)

        # Create IR operation
        ir_result = ir_func(bits_ir, self.int_registry)
        assert isinstance(ir_result, IR.Value)

        # Register constant expression
        if self.is_constant_expr(bits_ir):
            bits = self.constant_expr_value(bits_ir)
            assert hasattr(bits, op)
            result = getattr(bits, op)
            self.add_constant_expr(ir_result, result)

        return ir_rvalue(ir_result)

    def __struct_field(
        self,
        node: ast.Attribute,
        base: IR.Value | sv.LogicOp | sv.RegOp,
        struct_type: hwStructType,
    ) -> IR.Value:
        field_index = struct_type.get_field_index(node.attr)
        if field_index == IR.UnitAttr.get():
            raise SRSyntaxError(
                node,
                f"Field '{node.attr}' not found in "
                f"structure '{ir_alias_type_name(base)}'.",
            )

        # LHS
        if self.at_lhs:
            assert isinstance(base, sv.RegOp) or ir_is_result_of(
                base, "sv.struct_field_inout"
            )
            ir_result = sv.struct_field_inout(base, node.attr)
            assert isinstance(ir_result, IR.Value)
            return ir_result

        # RHS
        base = ir_rvalue(base)
        field_type = struct_type.get_field(node.attr)
        ir_result = hw.struct_extract(field_type, base, field_index)
        assert isinstance(ir_result, IR.Value)
        return ir_result

    def __allow_array(self) -> bool:
        if len(self.node_ast_stack) < 2:
            return False
        parent = self.node_ast_stack[-2]
        leaf = self.node_ast_stack[-1]
        return isinstance(parent, ast.Subscript) and parent.value is leaf

    def visit_Subscript(self, node: ast.Subscript) -> ConcatLHS | IR.Value:
        # Parse value.
        value = self.visit(node.value)

        # Allow `cat(...)[:]` as a workaround for LHS concatenation.
        # Not supported for rep(), which is immutable.
        if isinstance(value, ConcatLHS):
            assert self.at_lhs
            if isinstance(node.slice, ast.Slice):
                slice = node.slice
                if not (slice.step or slice.lower or slice.upper):
                    return value
            raise SRSyntaxError(
                node.slice,
                "Concatenation only supports complete assignment using [:].",
            )

        # Check value type.
        if isinstance(node.slice, (ast.Slice, ast.Tuple)):
            op_type = "part-select"
        else:
            op_type = "bit-select"
        if isinstance(value, int):
            raise SRSyntaxError(
                node.value,
                f"Value does not support {op_type} operation.",
            )
        if isinstance(value, IR.Value) and self.is_forced_i32_expr(value):
            raise SRSyntaxError(
                node.value,
                f"Integer expressions do not support {op_type} operation.",
            )
        is_array = False
        if ir_is_unpacked_array(value):
            is_array = True
            if isinstance(node.slice, (ast.Slice, ast.Tuple)):
                raise SRSyntaxError(
                    node.slice,
                    f"Array does not support {op_type} operation.",
                )
        elif isinstance(ir_inner_value_type(value), hwStructType):
            # LHS: sv.indexed_part_select_inout doesn't support structures.
            if self.at_lhs:
                raise SRSyntaxError(
                    node.value,
                    "Assigning to packed structure does not "
                    f"support {op_type} operation."
                    "\n- Assign to individual fields instead.",
                )
            # RHS: cast the packed structure to a bit vector.
            value = self.__bitcast_packed_ir(value)
        if not ir_is_indexable(value):
            raise SRSyntaxError(
                node.value,
                f"Value does not support {op_type} operation.",
            )

        # Parse slice/part/index.
        if isinstance(node.slice, ast.Slice):
            assert not is_array
            return self.__visit_slice(node.slice, value)
        elif isinstance(node.slice, ast.Tuple):
            assert not is_array
            return self.__visit_part_select(node.slice, value)
        else:
            if not is_array:
                return self.__visit_index(node.slice, value)
            else:
                return self.__visit_array_index(node.slice, value)

    def __visit_slice(self, node: ast.Slice, value: Any) -> IR.Value:
        if node.step is not None:
            raise SRSyntaxError(
                node, "Part-select does not support slice step."
            )

        # Parse slice.
        with self.expr_context(at_lhs=False):
            start_ir = self.visit(node.lower) if node.lower else 0
            stop_ir = self.visit(node.upper) if node.upper else -1

        # Get value width and handle parameterized width.
        value_width, value_type = ir_width_and_type(value)
        assert isinstance(value_type, IR.Type)  # not ConcatLHS
        if ir_is_param_int_type(value_type):
            assert value_width == 0
            if self.at_lhs:
                raise SRSyntaxError(
                    node,
                    "Cannot assign to part-select of "
                    "a parameterized width value.",
                )
            value_width = self.get_parameterized_type_width(value_type)
            if stop_ir == -1:
                # Extract a parameterized width part?
                assert False, "UNIMPLEMENTED"
        else:
            if stop_ir == -1:
                stop_ir = value_width

        # Check lower bound.
        if isinstance(start_ir, int):
            start = start_ir
        else:
            if self.is_constant_expr(start_ir):
                start = int(self.constant_expr_value(start_ir))
            else:
                raise SRSyntaxError(
                    node.lower,
                    "Lower bound must be an integer or Bits constant."
                    "\n- Use indexed part-select [start, +|-width] "
                    "for variable bounds.",
                )
        if start < 0 or start >= value_width:
            raise SRSyntaxError(
                node.lower,
                f"Lower bound {start} is out of range of "
                f"[0, {value_width-1}].",
            )

        # Check upper bound.
        if isinstance(stop_ir, int):
            stop = stop_ir
        else:
            if self.is_constant_expr(stop_ir):
                stop = int(self.constant_expr_value(stop_ir))
            else:
                raise SRSyntaxError(
                    node.upper,
                    "Upper bound must be an integer or Bits constant."
                    "\n- Use indexed part-select [start, +|-width] "
                    "for variable bounds.",
                )
        if stop <= 0 or stop > value_width:
            raise SRSyntaxError(
                node.upper,
                f"Upper bound {stop} is out of range of [1, {value_width}].",
            )
        if stop <= start:
            raise SRSyntaxError(
                node.upper, "Upper bound must be greater than lower bound."
            )

        # Access slice.
        width = stop - start
        if self.at_lhs:
            return self.__access_slice_lhs(value, start_ir, stop_ir, width)
        else:
            return self.__access_slice_rhs(
                value, start_ir, stop_ir, width, value_type
            )

    def __access_slice_lhs(
        self, value: Any, start: Any, stop: Any, width: int
    ) -> IR.Value:
        assert ir_is_indexable_lhs(value)
        assert width > 0

        # Lower bound IR.
        lower = ir_i32_op(start) if isinstance(start, int) else start
        assert isinstance(lower, IR.Value)

        # Upper bound IR.
        if isinstance(stop, int):
            upper = ir_i32_op(stop - 1)
        else:
            upper = ir_sub_one_op(stop)
        assert isinstance(upper, IR.Value)

        # Create indexed part-select operation with a fake base.
        fake_base = ir_concat_op(lower, upper)
        ir_result = sv.indexed_part_select_inout(value, fake_base, width)
        assert isinstance(ir_result, IR.Value)

        # Only patch the right-value of ConcatLHS.
        if self.in_concat:
            return ir_result

        # Patch: [{lower, upper} +: width] = --> [upper : lower] =
        patch_id = self.next_patch_id()
        ir_attach_name_hint(ir_result, patch_id)
        both_int = isinstance(start, int) and isinstance(stop, int)
        self.stmt_patches.append(
            StatementPatch(
                id=patch_id,
                old=rf"\[\{{(.*?), (.*?)\}} \+: {width}\] (<?=)",
                new=r"[\2:\1] \3" if both_int else r"[\2 : \1] \3",
                reason="LHS slice",
            )
        )

        return ir_result

    def __access_slice_rhs(
        self,
        value: Any,
        start: Any,
        stop: Any,
        width: int,
        value_type: IR.Type,
    ) -> IR.Value:
        assert isinstance(value, IR.Value)
        assert width > 0

        # Create comb.extract when both start and stop are integers.
        if not ir_is_param_int_type(value_type):
            if isinstance(start, int) and isinstance(stop, int):
                ir_result = ir_extract_op(value, start, width)
                return ir_rvalue(ir_result)

        # Lower bound IR.
        lower = ir_i32_op(start) if isinstance(start, int) else start
        assert isinstance(lower, IR.Value)

        # Upper bound IR.
        if isinstance(stop, int):
            upper = ir_i32_op(stop - 1)
        else:
            upper = ir_sub_one_op(stop)
        assert isinstance(upper, IR.Value)

        # Create indexed part-select operation with a fake base.
        fake_base = ir_concat_op(lower, upper)
        ir_result = sv.indexed_part_select(value, fake_base, width)
        assert isinstance(ir_result, IR.Value)

        # Patch: [{lower, upper} +: width] --> [upper : lower]
        patch_id = self.next_patch_id()
        ir_attach_name_hint(ir_result, patch_id)
        both_int = isinstance(start, int) and isinstance(stop, int)
        self.stmt_patches.append(
            StatementPatch(
                id=patch_id,
                old=rf"\[\{{(.*?), (.*?)\}} \+: {width}\]",
                new=r"[\2:\1]" if both_int else r"[\2 : \1]",
                reason="RHS slice",
            )
        )

        return ir_result

    # Handle Tuple in Subscript for part-select, not for general Tuple node.
    def __visit_part_select(self, node: ast.Tuple, value: Any) -> IR.Value:
        # Check selector tuple.
        if len(node.elts) not in (2, 3):
            raise SRSyntaxError(
                node,
                "Indexed part-select requires a tuple of "
                "(start, width[, ASC|DESC]).",
            )
        start_node = node.elts[0]
        width_node = node.elts[1]
        descending = False

        # Parse direction.
        if len(node.elts) == 3:
            with self.expr_context(at_lhs=False):
                dir = self.visit(node.elts[2])
                if ir_is_result_of(dir, "hw.constant") and ir_width(dir) == 1:
                    assert self.is_constant_expr(dir)
                    bits = self.constant_expr_value(dir)
                    assert isinstance(bits, Bits1)
                    descending = bool(bits == DESC)
                else:
                    raise SRSyntaxError(
                        node.elts[2],
                        "Part-select direction must be a Bits1 constant "
                        "(ASC|DESC).",
                    )

        # Parse start and width.
        with self.expr_context(at_lhs=False):
            start = self.visit(start_node)
            if isinstance(width_node, ast.UnaryOp):
                if isinstance(width_node.op, ast.USub):
                    width = self.visit(width_node)
                    if not isinstance(width, int):
                        if self.is_constant_expr(width):
                            raise SRSyntaxError(
                                width_node,
                                "For descending part-select, use negative "
                                "integer width or explicit DESC direction.",
                            )
                        # Variable width will be checked later
                else:
                    width = self.visit(width_node)
            else:
                width = self.visit(width_node)

        # Get value width and handle parameterized width.
        value_width, value_type = ir_width_and_type(value)
        assert isinstance(value_type, IR.Type)  # not ConcatLHS
        if ir_is_param_int_type(value_type):
            assert value_width == 0
            if self.at_lhs:
                raise SRSyntaxError(
                    node,
                    "Cannot assign to part-select of "
                    "a parameterized width value.",
                )
            value_width = self.get_parameterized_type_width(value_type)

        # Check start index.
        self.__check_range(start_node, "Start index", start, value_width)

        # Normalize and validate the part-select width.
        if isinstance(width, int):
            if width < 0:
                if descending:  # Set by DESC flag
                    raise SRSyntaxError(
                        width_node,
                        "Descending part-select width must be "
                        "a positive constant expression.",
                    )
                else:
                    descending = True
                    width = -width
            width_value = width
        elif self.is_constant_expr(width):
            width_value = int(self.constant_expr_value(width))
        else:
            raise SRSyntaxError(
                width_node, "Part-select width must be a constant expression."
            )
        assert width_value > 0

        # Check part range.
        if isinstance(start, int):
            start_value = start
        elif self.is_constant_expr(start):
            start_value = int(self.constant_expr_value(start))
        else:
            assert not self.connecting
            start_value = None  # Variable start
        if start_value is not None:
            if descending:
                # signal[start -: width] == signal[start : start-width+1]
                upper = start_value
                lower = start_value - width_value + 1
                if lower < 0:
                    raise SRSyntaxError(
                        width_node,
                        f"Part-select [{start_value} -: {width_value}] lower "
                        f"bound {lower} exceeds {value_width}-bit vector.",
                    )
            else:
                # signal[start +: width] == signal[start+width-1 : start]
                lower = start_value
                upper = start_value + width_value - 1
                if upper >= value_width:
                    raise SRSyntaxError(
                        width_node,
                        f"Part-select [{start_value} +: {width_value}] upper "
                        f"bound {upper} exceeds {value_width}-bit vector.",
                    )

        # Access part-select.
        if self.at_lhs:
            return self.__access_part_lhs(value, start, width, descending)
        else:
            return self.__access_part_rhs(value, start, width, descending)

    def __check_range(
        self,
        node: ast.expr,
        op_type: str,
        value: Any,
        upper: int,
    ) -> None:
        assert isinstance(upper, int) and upper > 0

        # Integer value
        if isinstance(value, int):
            if value < 0 or value >= upper:
                raise SRSyntaxError(
                    node,
                    f"{op_type} {value} is out of range [0, {upper-1}].",
                )
            return

        # Constant expression value
        if self.is_constant_expr(value):
            # 'upper' may be wider than 'value', so convert 'value' to integers
            value_int = int(self.constant_expr_value(value))
            if value_int < 0 or value_int >= upper:
                raise SRSyntaxError(
                    node,
                    f"{op_type} {value_int} is out of range [0, {upper-1}].",
                )
            return

        # Variable expression value
        assert isinstance(value, IR.Value)
        if self.is_forced_i32_expr(value):
            # TODO check loop variable range
            # TODO i32 module parameter expression
            return
        if self.connecting:
            assert op_type in ("Index", "Start index")
            raise SRSyntaxError(
                node,
                f"Connection (@=) requires constant {op_type.lower()}."
                "\n- Use /= in @comb blocks for variable indexing.",
            )
        value_width, value_type = ir_width_and_type(value)
        if ir_is_param_int_type(value_type):
            # No check for parameterized width integers.
            return
        assert value_width > 0
        if upper & (upper - 1) == 0:  # power of 2
            threshold = upper
        else:
            threshold = upper * 2
        if (1 << value_width) > threshold:
            raise SRSyntaxError(
                node,
                f"{op_type} width {value_width} is too wide for "
                f"range [0, {upper-1}]."
                f"\n- {FIX_WIDTH}",
            )

    def __access_part_lhs(
        self, value: Any, base: Any, width: Any, descending: bool
    ) -> IR.Value:
        assert ir_is_indexable_lhs(value)

        # Base IR
        if isinstance(base, int):
            base = ir_i32_op(base)
        assert isinstance(base, IR.Value)

        # Create indexed part-select operation when the width is an integer.
        if isinstance(width, int):
            ir_result = sv.indexed_part_select_inout(
                value, base, width, decrement=descending
            )
            assert isinstance(ir_result, IR.Value)
            return ir_result

        # Create indexed part-select operation with a fake base.
        assert isinstance(width, IR.Value) and self.is_constant_expr(width)
        fake_base = ir_concat_op(base, width)
        width_value = int(self.constant_expr_value(width))
        assert isinstance(width_value, int) and width_value > 0
        ir_result = sv.indexed_part_select_inout(
            value, fake_base, width_value, decrement=descending
        )
        assert isinstance(ir_result, IR.Value)

        # Only patch the right-value of ConcatLHS.
        if self.in_concat:
            return ir_result

        # Patch: [{base, width} +: width_value] = --> [base +: width] =
        patch_id = self.next_patch_id()
        ir_attach_name_hint(ir_result, patch_id)
        desc = "-" if descending else "+"
        self.stmt_patches.append(
            StatementPatch(
                id=patch_id,
                old=rf"\[\{{(.*?), (.*?)\}} \{desc}: {width_value}\] (<?=)",
                new=rf"[\1 {desc}: \2] \3",
                reason="LHS part-select",
            )
        )

        return ir_result

    def __access_part_rhs(
        self, value: Any, base: Any, width: Any, descending: bool
    ) -> IR.Value:
        assert isinstance(value, IR.Value)

        # Base IR
        if isinstance(base, int):
            base = ir_i32_op(base)
        assert isinstance(base, IR.Value)

        # Create indexed part-select operation when the width is an integer.
        if isinstance(width, int):
            ir_result = sv.indexed_part_select(
                value, base, width, decrement=descending
            )
            assert isinstance(ir_result, IR.Value)
            return ir_result

        # Create indexed part-select operation with a fake base.
        assert isinstance(width, IR.Value) and self.is_constant_expr(width)
        fake_base = ir_concat_op(base, width)
        width_value = int(self.constant_expr_value(width))
        assert isinstance(width_value, int) and width_value > 0
        ir_result = sv.indexed_part_select(
            value, fake_base, width_value, decrement=descending
        )
        assert isinstance(ir_result, IR.Value)

        # Patch: [{base, width} +: width_value] --> [base +: width]
        patch_id = self.next_patch_id()
        ir_attach_name_hint(ir_result, patch_id)
        desc = "-" if descending else "+"
        self.stmt_patches.append(
            StatementPatch(
                id=patch_id,
                old=rf"\[\{{(.*?), (.*?)\}} \{desc}: {width_value}\]",
                new=rf"[\1 {desc}: \2]",
                reason="RHS part-select",
            )
        )

        return ir_result

    def __visit_index(self, node: ast.expr, value: Any) -> IR.Value:
        # Parse index.
        with self.expr_context(at_lhs=False):
            index = self.visit(node)

        # Get value width and handle parameterized width.
        value_width, value_type = ir_width_and_type(value)
        assert isinstance(value_type, IR.Type)  # not ConcatLHS
        if ir_is_param_int_type(value_type):
            assert value_width == 0
            if self.at_lhs:
                raise SRSyntaxError(
                    node,
                    "Cannot assign to bit-select of "
                    "a parameterized width value.",
                )
            value_width = self.get_parameterized_type_width(value_type)

        # Check index.
        self.__check_range(node, "Index", index, value_width)

        # Access bit-select.
        if self.at_lhs:
            return self.__access_index_lhs(value, index)
        else:
            return self.__access_index_rhs(value, index, value_type)

    def __access_index_lhs(self, value: Any, index: Any) -> IR.Value:
        assert ir_is_indexable_lhs(value)

        # Create indexed part-select operation.
        if isinstance(index, int):
            index = ir_i32_op(index)
        assert isinstance(index, IR.Value)
        ir_result = sv.indexed_part_select_inout(value, index, 1)
        assert isinstance(ir_result, IR.Value)

        # Only patch the right-value of ConcatLHS.
        if self.in_concat:
            return ir_result

        # Patch: [index +: 1] = --> [index] =
        patch_id = self.next_patch_id()
        ir_attach_name_hint(ir_result, patch_id)
        self.stmt_patches.append(
            StatementPatch(
                id=patch_id,
                # Also match: [...][index +: 1] <=
                old=r"\[(.*?) \+: 1\] (<?=)",  # Only one [] at LHS
                new=r"[\1] \2",
                reason="LHS index",
            )
        )

        return ir_result

    def __access_index_rhs(
        self, value: IR.Value, index: Any, value_type: IR.Type
    ) -> IR.Value:
        assert isinstance(value, IR.Value)

        # Create comb.extract when the index is an integer.
        if not ir_is_param_int_type(value_type):
            if isinstance(index, int):
                ir_result = ir_extract_op(value, index, 1)
                return ir_rvalue(ir_result)

        # Force spilling the index by adding zero.
        if isinstance(index, int):
            index = ir_i32_op(index)
        assert isinstance(index, IR.Value)
        tagged_index = ir_add_zero_op(index)

        # Create indexed part-select operation when the index is an expression.
        ir_result = sv.indexed_part_select(value, tagged_index, 1)
        assert isinstance(ir_result, IR.Value)

        # Patch: [index +: 1] --> [index]
        patch_id = self.next_patch_id()
        ir_attach_name_hint(ir_result, patch_id)
        self.stmt_patches.append(
            StatementPatch(
                id=patch_id,
                # Also match: [...][index +: 1]
                old=r"\[(.*?) \+: 1\]",
                new=r"[\1]",
                reason="RHS index",
            )
        )

        return ir_result

    def __visit_array_index(self, node: ast.expr, value: Any) -> IR.Value:
        # Parse index.
        with self.expr_context(at_lhs=False):
            index = self.visit(node)

        # Get array size.
        array_type = ir_inner_value_type(value)
        if ir_is_param_unpacked_array_type(array_type):
            size = self.get_parameterized_type_width(array_type)
        else:
            size = ir_array_size(value)

        # Check index.
        self.__check_range(node, "Index", index, size)
        if isinstance(index, int):
            index = ir_i32_op(index)
        assert isinstance(index, IR.Value)

        # Create IR operation.
        assert isinstance(value, sv.LogicOp)
        ir_result = sv.array_index_inout(value, index)
        assert isinstance(ir_result, IR.Value)

        # Coerce parameterized width element type at RHS.
        if not self.at_lhs:
            elem_type = ir_value_type(ir_result)
            if ir_is_param_int_type(elem_type):
                rvalue = ir_rvalue(ir_result)
                return ir_coerce_param_int_value(rvalue, elem_type)

        return self.__access_signal_ir(ir_result)

    # Expression: operators
    #
    _ast_to_ir_ops = {
        # Unary operators
        ast.Invert: ir_invert_op,
        ast.Not: ir_bool_not_op,
        ast.UAdd: ir_pass_op,
        ast.USub: ir_negate_op,
        # Binary operators
        ast.BitAnd: comb.AndOp,
        ast.BitOr: comb.OrOp,
        ast.BitXor: comb.XorOp,
        ast.Add: comb.AddOp,
        ast.Sub: comb.SubOp,
        ast.Mult: comb.MulOp,
        # Boolean operators
        ast.And: ir_bool_and_op,
        ast.Or: ir_bool_or_op,
        # Comparison operators
        ast.Eq: comb.EqOp,
        ast.NotEq: comb.NeOp,
        ast.Lt: comb.LtUOp,
        ast.LtE: comb.LeUOp,
        ast.Gt: comb.GtUOp,
        ast.GtE: comb.GeUOp,
    }

    def visit_UnaryOp(self, node: ast.UnaryOp) -> int | IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(node, "Cannot assign to a unary expression.")

        # Skip unary '+/-' operator for integers.
        if (
            isinstance(node.op, (ast.UAdd, ast.USub))
            and isinstance(node.operand, ast.Constant)
            and isinstance(node.operand.value, int)
        ):
            value = node.operand.value
            if isinstance(node.op, ast.USub):
                value = -value
            return value

        # Get operator.
        assert type(node.op) in self._ast_to_ir_ops
        operator = self._ast_to_ir_ops[type(node.op)]
        assert type(operator) is FunctionType

        # Parse operand.
        operand = self.visit(node.operand)
        if isinstance(operand, int):
            # Fold integer expression.
            eval = ast_eval_func(node.op)
            return eval(operand)
        assert isinstance(operand, IR.Value)

        # Check enum type.
        operand_type = ir_inner_value_type(operand)
        if ir_is_enum_type(operand_type):
            raise SRSyntaxError(
                node.operand,
                "Enum value cannot be used in a unary expression.",
            )

        # Create IR operation.
        ir_result = operator(operand, self.int_registry)
        assert isinstance(ir_result, IR.Value)

        # Register constant expression.
        constant_expr = self.is_constant_expr(operand)
        if constant_expr:
            bits = self.constant_expr_value(operand)
            eval = ast_eval_func(node.op)
            result = eval(bits)
            self.add_constant_expr(ir_result, result)

        # Register forced i32 expression.
        if not isinstance(node.op, ast.Not):
            if self.is_forced_i32_expr(operand) and operator is not ir_pass_op:
                if constant_expr:
                    i32_expr_type = ForcedI32Type.CONSTANT_EXPR
                else:
                    i32_expr_type = ForcedI32Type.VARIABLE_EXPR
                self.add_forced_i32_expr(ir_result, i32_expr_type)

        return ir_rvalue(ir_result)

    def visit_BinOp(self, node: ast.BinOp) -> int | IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(node, "Cannot assign to a binary expression.")

        # Replication (**) operator
        if isinstance(node.op, ast.Pow):
            return self.__visit_pow_op(node)

        # Shift operators
        if isinstance(node.op, (ast.LShift, ast.RShift)):
            return self.__visit_shift_op(node)

        # Check operator.
        if type(node.op) not in self._ast_to_ir_ops:
            raise SRSyntaxError(
                node, f"Operator '{ast_op_name(node.op)}' is not supported."
            )
        operator = self._ast_to_ir_ops[type(node.op)]
        assert type(operator) is not FunctionType

        # Parse operands.
        # Width/type inference rules:
        # 1. Use left operand width if available.
        # 2. Otherwise, use right operand width.
        # 3. If both operands are integers, fold the integer expression.
        left = self.visit(node.left)
        right = self.visit(node.right)
        forced_i32_expr = False
        if isinstance(left, int) and isinstance(right, int):
            # Fold the integer expression.
            eval = ast_eval_func(node.op)
            return eval(left, right)
        if isinstance(left, int):
            assert not isinstance(right, int)
            right_ir = right
            right_width, right_type = ir_width_and_type(right_ir)
            left_width, left_type = right_width, right_type
            left_ir = self.__int_constant(node.left, left_type, left)
            forced_i32_expr = self.is_forced_i32_expr(right_ir)
        elif isinstance(right, int):
            assert not isinstance(left, int)
            left_ir = left
            left_width, left_type = ir_width_and_type(left_ir)
            right_width, right_type = left_width, left_type
            right_ir = self.__int_constant(node.right, right_type, right)
            forced_i32_expr = self.is_forced_i32_expr(left_ir)
        else:
            left_ir = left
            left_width, left_type = ir_width_and_type(left_ir)
            right_ir = right
            right_width, right_type = ir_width_and_type(right_ir)
            # Check parameterized widths.
            if self.__param_width_types_mismatch(left_type, right_type):
                raise SRSyntaxError(
                    node,
                    f"Parameterized width mismatch in binary operation."
                    f"\n- {FIX_PARAM_WIDTH}",
                )
            # Truncate forced i32 operand.
            forced_i32_left = self.is_forced_i32_expr(left_ir)
            forced_i32_right = self.is_forced_i32_expr(right_ir)
            if forced_i32_left and forced_i32_right:
                forced_i32_expr = True
            elif forced_i32_left:
                assert left_width == 32 and 0 < right_width <= 32
                if right_width < 32:
                    left_ir = ir_extract_op(left_ir, 0, right_width)
                    left_width = right_width
                forced_i32_expr = False
            elif forced_i32_right:
                assert right_width == 32 and 0 < left_width <= 32
                if left_width < 32:
                    right_ir = ir_extract_op(right_ir, 0, left_width)
                    right_width = left_width
                forced_i32_expr = False
        assert isinstance(left_ir, IR.Value)
        assert isinstance(right_ir, IR.Value)

        # Check enum types.
        if ir_is_enum_type(left_type) or ir_is_enum_type(right_type):
            raise SRSyntaxError(
                node,
                "Enum value cannot be used in a binary expression.",
            )

        # Check operand widths.
        if left_width != right_width:
            op = ast_op_name(node.op)
            raise SRSyntaxError(
                node,
                f"Width mismatch: Bits{left_width} {op} Bits{right_width}"
                f"\n- {FIX_WIDTH}",
            )

        # Create IR operation.
        ir_op = operator.create(left_ir, right_ir)
        if isinstance(ir_op.result, ir_support.OpOperand):
            ir_result = ir_op.result.value  # Builder.OpOperand.OpResult
        else:
            ir_result = ir_op.result
        assert isinstance(ir_result, IR.Value)

        # Register constant expression.
        constant_left = self.is_constant_expr(left_ir)
        constant_right = self.is_constant_expr(right_ir)
        constant_expr = constant_left and constant_right
        if constant_expr:
            left_bits = self.constant_expr_value(left_ir)
            right_bits = self.constant_expr_value(right_ir)
            eval = ast_eval_func(node.op)
            result = eval(left_bits, right_bits)
            self.add_constant_expr(ir_result, result)

        # Register forced i32 expression.
        if forced_i32_expr:
            if constant_expr:
                i32_expr_type = ForcedI32Type.CONSTANT_EXPR
            else:
                i32_expr_type = ForcedI32Type.VARIABLE_EXPR
            self.add_forced_i32_expr(ir_result, i32_expr_type)

        return ir_rvalue(ir_result)

    def __visit_pow_op(self, node: ast.BinOp) -> IR.Value:
        assert not self.at_lhs

        # Parse operand.
        operand = self.visit(node.left)
        if isinstance(operand, int):
            raise SRSyntaxError(
                node.left,
                "Cannot replicate an integer constant.",
            )
        assert isinstance(operand, IR.Value)
        if self.is_forced_i32_expr(operand):
            raise SRSyntaxError(
                node.left,
                "Cannot replicate an integer expression.",
            )
        operand_type = ir_inner_value_type(operand)
        if ir_is_param_int_type(operand_type):
            raise SRSyntaxError(
                node.left,
                "Cannot replicate a value with parameterized width.",
            )
        if ir_is_enum_type(operand_type):
            raise SRSyntaxError(
                node.left,
                "Cannot replicate an enum value.",
            )

        # Parse count.
        count = self.visit(node.right)
        if not isinstance(count, int):
            raise SRSyntaxError(
                node.right,
                "Replication count must be an integer constant.",
            )
        if count < 0:
            raise SRSyntaxError(
                node.right, "Replication count must be non-negative."
            )

        # Create IR operation.
        ir_result = ir_replicate_op(count, operand)

        # Register constant expression.
        if self.is_constant_expr(operand):
            bits = self.constant_expr_value(operand)
            result = rep(count, bits).data_bits
            self.add_constant_expr(ir_result, result)
        return ir_rvalue(ir_result)

    def __visit_shift_op(self, node: ast.BinOp) -> int | IR.Value:
        assert not self.at_lhs

        # Operator
        if isinstance(node.op, ast.LShift):
            operator = comb.ShlOp
        elif isinstance(node.op, ast.RShift):
            operator = comb.ShrUOp

        # Parse value and shift amount.
        value = self.visit(node.left)
        shamt = self.visit(node.right)
        if isinstance(value, int):
            if isinstance(shamt, int):
                # Fold integer expression.
                eval = ast_eval_func(node.op)
                return eval(value, shamt)
            raise SRSyntaxError(
                node.right,
                "Integer shift supports only integer constant "
                "as shift amount."
                "\n- Use Bits constant with explicit width for "
                "variable shift amount.",
            )
        if isinstance(value, SignedValue):
            if not isinstance(node.op, ast.RShift):
                raise SRSyntaxError(
                    node.left,
                    "Signed value supports only right shift operation.",
                )
            operator = comb.ShrSOp
            value_ir = value.bits_ir
        else:
            # Take all forced i32 expressions as signed.
            if isinstance(node.op, ast.RShift):
                if self.is_forced_i32_expr(value):
                    operator = comb.ShrSOp
            value_ir = value
        assert isinstance(value_ir, IR.Value)
        value_width, value_type = ir_width_and_type(value_ir)
        assert isinstance(value_type, IR.Type)

        # Check enum type.
        if ir_is_enum_type(value_type):
            raise SRSyntaxError(
                node.left,
                "Enum value cannot be used in a shift expression.",
            )

        # Check shift amount for non-parameterized value width.
        if value_width > 0:
            assert isinstance(value_type, IR.IntegerType)
            self.__check_range(node.right, "Shift amount", shamt, value_width)

        # Align the shift amount width with the value width for comb.sh*.
        shamt_ir = self.__align_shamt_to_type(node, shamt, value_type)

        # Create IR operation.
        ir_op = operator.create(value_ir, shamt_ir)
        ir_result = ir_op.result.value  # Builder.OpOperand.OpResult
        assert isinstance(ir_result, IR.Value)

        # Register constant expression.
        constant_value = self.is_constant_expr(value_ir)
        constant_shamt = self.is_constant_expr(shamt_ir)
        constant_expr = constant_value and constant_shamt
        if constant_expr:
            value_bits = self.constant_expr_value(value_ir)
            shamt_bits = self.constant_expr_value(shamt_ir)
            eval = ast_eval_func(node.op)
            result = eval(value_bits, shamt_bits)
            self.add_constant_expr(ir_result, result)

        # Register forced i32 expression.
        if self.is_forced_i32_expr(value_ir):
            if constant_expr:
                i32_expr_type = ForcedI32Type.CONSTANT_EXPR
            else:
                i32_expr_type = ForcedI32Type.VARIABLE_EXPR
            self.add_forced_i32_expr(ir_result, i32_expr_type)

        return ir_rvalue(ir_result)

    def __align_shamt_to_type(
        self, node: ast.BinOp, shamt: Any, value_type: IR.Type
    ) -> IR.Value:
        # Parameterized width value
        if ir_is_param_int_type(value_type):
            # Integer shift amount
            if isinstance(shamt, int):
                return self.__int_constant(node.right, value_type, shamt)

            # Parameterized width shift amount
            assert isinstance(shamt, IR.Value)
            _, shamt_type = ir_width_and_type(shamt)
            if self.__param_width_types_mismatch(value_type, shamt_type):
                raise SRSyntaxError(
                    node,
                    f"Parameterized width mismatch in shift operation."
                    f"\n- {FIX_PARAM_WIDTH}",
                )
            return shamt

        # Fixed width value
        width = ir_type_width(value_type)

        # Integer shift amount
        if isinstance(shamt, int):
            shamt_ir = self.__int_constant(node.right, width, shamt)

            # Mark the shift amount with an extra {}.
            ir_result = ir_concat_op(shamt_ir)
            assert isinstance(ir_result, IR.Value)

            # Register constant expression.
            shamt_bits = self.constant_expr_value(shamt_ir)
            self.add_constant_expr(ir_result, shamt_bits)
            return ir_result

        # IR shift amount
        assert isinstance(shamt, IR.Value)
        shamt_width, shamt_type = ir_width_and_type(shamt)
        if self.__param_width_types_mismatch(value_type, shamt_type):
            raise SRSyntaxError(
                node,
                f"Parameterized width mismatch in shift operation."
                f"\n- {FIX_PARAM_WIDTH}",
            )

        # Check enum type.
        if ir_is_enum_type(shamt_type):
            raise SRSyntaxError(
                node.right,
                "Enum value cannot be used as shift amount.",
            )

        # The same width is already aligned.
        if shamt_width == width:
            return shamt

        # Truncate or extend the shift amount.
        if shamt_width > width:
            ir_result = ir_extract_op(shamt, 0, width)
        else:
            padding_ir = ir_constant_op(width - shamt_width, 0)
            ir_result = ir_concat_op(padding_ir, shamt)
        assert isinstance(ir_result, IR.Value)

        # Register constant expression.
        if self.is_constant_expr(shamt):
            shamt_value = int(self.constant_expr_value(shamt))
            assert shamt_value < (1 << width)
            shamt_bits = Bits(width, shamt_value)
            self.add_constant_expr(ir_result, shamt_bits)

        return ir_result

    def visit_BoolOp(self, node: ast.BoolOp) -> int | IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(node, "Cannot assign to a boolean expression.")

        # Get operator.
        assert type(node.op) in self._ast_to_ir_ops
        operator = self._ast_to_ir_ops[type(node.op)]
        assert type(operator) is FunctionType

        # Parse all operands.
        operands = [self.visit(v) for v in node.values]
        if all([isinstance(v, int) for v in operands]):
            # Fold integer expression.
            eval = ast_eval_func(node.op)
            return eval(operands)
        value_irs = []
        value_types = []
        for i, operand in enumerate(operands):
            if isinstance(operand, int):
                if operand == 0 or operand == 1:
                    value_ir = self.__int_constant(node.values[i], 1, operand)
                else:
                    value_ir = self.__int_constant(node.values[i], 32, operand)
            else:
                value_ir = operand
            assert isinstance(value_ir, IR.Value)
            value_irs.append(value_ir)
            value_types.append(ir_inner_value_type(value_ir))

        # Check enum types.
        any_enum = any([ir_is_enum_type(t) for t in value_types])
        if any_enum:
            raise SRSyntaxError(
                node,
                "Enum value cannot be used in a boolean expression.",
            )

        # Check if Bool() conversion is needed.
        # Ensure Python and/or always produce 1-bit value (0/1/Bits1).
        all_b1 = all([ir_type_width(t) == 1 for t in value_types])
        if not all_b1 and not self.__in_bool_context():
            op_name = "and" if isinstance(node.op, ast.And) else "or"
            raise SRSyntaxError(
                node,
                f"Boolean '{op_name}' requires Bool() conversion."
                f"\n- {FIX_BOOL}",
            )

        # Create IR operation.
        ir_result = operator(*value_irs, int_registry=self.int_registry)
        assert isinstance(ir_result, IR.Value)

        # Register constant expression.
        all_constant = all([self.is_constant_expr(v) for v in value_irs])
        if all_constant:
            bits_list = [self.constant_expr_value(v) for v in value_irs]
            eval = ast_eval_func(node.op)
            result = eval(bits_list)
            self.add_constant_expr(ir_result, result)

        return ir_rvalue(ir_result)

    def __in_bool_context(self) -> bool:
        if len(self.node_ast_stack) < 2:
            return False
        parent = self.node_ast_stack[-2]
        # Bool()
        if isinstance(parent, ast.Call) and hasattr(parent.func, "id"):
            func_name = getattr(parent.func, "id")
            return func_name == "Bool"
        # not
        if isinstance(parent, ast.UnaryOp):
            return isinstance(parent.op, ast.Not)
        # and/or
        return isinstance(parent, ast.BoolOp)

    def visit_IfExp(self, node: ast.IfExp) -> int | IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(
                node, "Cannot assign to a conditional expression."
            )

        # Parse condition.
        condition = self.visit(node.test)
        if isinstance(condition, int):
            condition_ir = self.__int_constant(node.test, 1, bool(condition))
        else:
            cond_bool_ir = ir_bool_bit_op(condition, self.int_registry)
            condition_ir = ir_rvalue(cond_bool_ir)
        assert isinstance(condition_ir, IR.Value)

        # Parse values.
        then_value = self.visit(node.body)
        else_value = self.visit(node.orelse)
        forced_i32_expr = False
        if isinstance(then_value, int) and isinstance(else_value, int):
            # Fold integer expression.
            if isinstance(condition, int):
                return then_value if condition else else_value
            raise SRSyntaxError(
                node,
                "Cannot infer width for integer constants "
                "in a conditional expression.",
            )
        if isinstance(then_value, int):
            assert not isinstance(else_value, int)
            else_ir = else_value
            else_width, else_type = ir_width_and_type(else_ir)
            if ir_is_enum_type(else_type):
                raise SRSyntaxError(
                    node.body, "Cannot convert integer constant to enum."
                )
            then_width, then_type = else_width, else_type
            then_ir = self.__int_constant(node.body, then_type, then_value)
            forced_i32_expr = self.is_forced_i32_expr(else_ir)
        elif isinstance(else_value, int):
            assert not isinstance(then_value, int)
            then_ir = then_value
            then_width, then_type = ir_width_and_type(then_ir)
            if ir_is_enum_type(then_type):
                raise SRSyntaxError(
                    node.orelse, "Cannot convert integer constant to enum."
                )
            else_width, else_type = then_width, then_type
            else_ir = self.__int_constant(node.orelse, else_type, else_value)
            forced_i32_expr = self.is_forced_i32_expr(then_ir)
        else:
            then_ir = then_value
            then_width, then_type = ir_width_and_type(then_ir)
            else_ir = else_value
            else_width, else_type = ir_width_and_type(else_ir)
            # Check parameterized widths.
            if self.__param_width_types_mismatch(then_type, else_type):
                raise SRSyntaxError(
                    node,
                    f"Parameterized width mismatch in conditional expression."
                    f"\n- {FIX_PARAM_WIDTH}",
                )
            # Truncate forced i32 operand.
            forced_i32_then = self.is_forced_i32_expr(then_ir)
            forced_i32_else = self.is_forced_i32_expr(else_ir)
            if forced_i32_then and forced_i32_else:
                forced_i32_expr = True
            elif forced_i32_then:
                assert then_width == 32 and 0 < else_width <= 32
                if else_width < 32:
                    then_ir = ir_extract_op(then_ir, 0, else_width)
                    then_width = else_width
                forced_i32_expr = False
            elif forced_i32_else:
                assert else_width == 32 and 0 < then_width <= 32
                if then_width < 32:
                    else_ir = ir_extract_op(else_ir, 0, then_width)
                    else_width = then_width
                forced_i32_expr = False
        assert isinstance(then_ir, IR.Value)
        assert isinstance(else_ir, IR.Value)

        # Check enum types.
        if ir_is_enum_type(then_type) or ir_is_enum_type(else_type):
            if then_type != else_type:
                raise SRSyntaxError(
                    node,
                    "Enum type mismatch in conditional expression.",
                )

        # Check value widths.
        if then_width != else_width:
            raise SRSyntaxError(
                node,
                f"Width mismatch: <cond> ? Bits{then_width} : Bits{else_width}"
                f"\n- {FIX_WIDTH}",
            )

        # Create IR operation.
        ir_result = comb.MuxOp.create(condition_ir, then_ir, else_ir).result
        assert isinstance(ir_result, IR.Value)

        # Register constant expression.
        constant_then = self.is_constant_expr(then_ir)
        constant_else = self.is_constant_expr(else_ir)
        constant_expr = False
        if (
            self.is_constant_expr(condition_ir)
            and constant_then
            and constant_else
        ):
            constant_expr = True
            cond_bits = self.constant_expr_value(condition_ir)
            then_bits = self.constant_expr_value(then_ir)
            else_bits = self.constant_expr_value(else_ir)
            result = then_bits if bool(cond_bits) else else_bits
            self.add_constant_expr(ir_result, result)

        # Register forced i32 expression.
        if forced_i32_expr:
            if constant_expr:
                i32_expr_type = ForcedI32Type.CONSTANT_EXPR
            else:
                i32_expr_type = ForcedI32Type.VARIABLE_EXPR
            self.add_forced_i32_expr(ir_result, i32_expr_type)

        return ir_rvalue(ir_result)

    _signed_ir_ops = {
        comb.EqOp: comb.EqOp,
        comb.NeOp: comb.NeOp,
        comb.LtUOp: comb.LtSOp,
        comb.LeUOp: comb.LeSOp,
        comb.GtUOp: comb.GtSOp,
        comb.GeUOp: comb.GeSOp,
    }

    def visit_Compare(self, node: ast.Compare) -> int | IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(
                node, "Cannot assign to a comparison expression."
            )

        if len(node.ops) != 1 or len(node.comparators) != 1:
            raise SRSyntaxError(
                node, "Only single comparison (a OP b) is supported."
            )

        # Check operator.
        cmp_op = node.ops[0]
        if type(cmp_op) not in self._ast_to_ir_ops:
            raise SRSyntaxError(
                node, f"Operator '{ast_op_name(cmp_op)}' is not supported."
            )
        operator = self._ast_to_ir_ops[type(cmp_op)]
        assert type(operator) is not FunctionType

        # Parse operands.
        # Infer operand width/type as in BinOp.
        left = self.visit(node.left)
        right_node = node.comparators[0]
        right = self.visit(right_node)
        if isinstance(left, int) and isinstance(right, int):
            # Fold integer expression.
            eval = ast_eval_func(cmp_op)
            return eval(left, right)
        if isinstance(left, SignedValue):
            if not isinstance(right, (int, SignedValue)):
                raise SRSyntaxError(
                    right_node,
                    "Signed comparison requires both operands to be signed.",
                )
            operator = self._signed_ir_ops[operator]
            left = left.bits_ir
            if isinstance(right, SignedValue):
                right = right.bits_ir
        elif isinstance(right, SignedValue):
            if not isinstance(left, int):
                raise SRSyntaxError(
                    node.left,
                    "Signed comparison requires both operands to be signed.",
                )
            operator = self._signed_ir_ops[operator]
            right = right.bits_ir
        if isinstance(left, int):
            assert not isinstance(right, int)
            right_ir = right
            right_width, right_type = ir_width_and_type(right_ir)
            if ir_is_enum_type(right_type):
                raise SRSyntaxError(
                    node.left, "Cannot convert integer constant to enum."
                )
            left_width, left_type = right_width, right_type
            left_ir = self.__int_constant(node.left, left_type, left)
        elif isinstance(right, int):
            assert not isinstance(left, int)
            left_ir = left
            left_width, left_type = ir_width_and_type(left_ir)
            if ir_is_enum_type(left_type):
                raise SRSyntaxError(
                    right_node, "Cannot convert integer constant to enum."
                )
            right_width, right_type = left_width, left_type
            right_ir = self.__int_constant(right_node, right_type, right)
        else:
            left_ir = left
            left_width, left_type = ir_width_and_type(left_ir)
            right_ir = right
            right_width, right_type = ir_width_and_type(right_ir)
            # Check parameterized widths.
            if self.__param_width_types_mismatch(left_type, right_type):
                raise SRSyntaxError(
                    node,
                    f"Parameterized width mismatch in comparison operation."
                    f"\n- {FIX_PARAM_WIDTH}",
                )
            # Truncate forced i32 operand.
            forced_i32_left = self.is_forced_i32_expr(left_ir)
            forced_i32_right = self.is_forced_i32_expr(right_ir)
            if forced_i32_left and forced_i32_right:
                assert left_width == 32 and right_width == 32
            elif forced_i32_left:
                assert left_width == 32 and 0 < right_width <= 32
                if right_width < 32:
                    left_ir = ir_extract_op(left_ir, 0, right_width)
                    left_width = right_width
            elif forced_i32_right:
                assert right_width == 32 and 0 < left_width <= 32
                if left_width < 32:
                    right_ir = ir_extract_op(right_ir, 0, left_width)
                    right_width = left_width
        assert isinstance(left_ir, IR.Value)
        assert isinstance(right_ir, IR.Value)

        # Create hw.enum.cmp for enum types.
        if ir_is_enum_type(left_type) or ir_is_enum_type(right_type):
            if left_type != right_type:
                raise SRSyntaxError(
                    node,
                    "Enum type mismatch in comparison expression.",
                )
            if not isinstance(cmp_op, (ast.Eq, ast.NotEq)):
                raise SRSyntaxError(
                    node,
                    "Only '==' and '!=' comparisons are supported "
                    "for enum values.",
                )
            ir_result = hw.enum_cmp(left_ir, right_ir)
            assert isinstance(ir_result, IR.Value)
            if isinstance(cmp_op, ast.NotEq):
                ir_result = ir_invert_op(ir_result, self.int_registry)
            return ir_rvalue(ir_result)

        # Check operand widths.
        if left_width != right_width:
            op = ast_op_name(cmp_op)
            raise SRSyntaxError(
                node,
                f"Width mismatch: Bits{left_width} {op} Bits{right_width}"
                f"\n- {FIX_WIDTH}",
            )

        # Create IR operation.
        ir_op = operator.create(left_ir, right_ir)
        ir_result = ir_op.result.value  # Builder.OpOperand.OpResult
        assert isinstance(ir_result, IR.Value)

        # Register constant expression.
        constant_left = self.is_constant_expr(left_ir)
        constant_right = self.is_constant_expr(right_ir)
        if constant_left and constant_right:
            left_bits = self.constant_expr_value(left_ir)
            right_bits = self.constant_expr_value(right_ir)
            eval = ast_eval_func(cmp_op)
            result = eval(left_bits, right_bits)
            self.add_constant_expr(ir_result, result)

        return ir_rvalue(ir_result)

    # Expression: function calls
    # Bits constants, built-in functions, and user-defined functions
    #
    def visit_Call(self, node: ast.Call) -> ConcatLHS | LoopRange | IR.Value:
        obj = self.visit(node.func)
        assert obj

        # Bits subclass
        if isinstance(obj, type) and issubclass(obj, Bits):
            return self.__bits_constructor(node.func, obj, node.args)

        # Bits method
        if isinstance(obj, BitsMethod):
            match obj.method_name:
                case "ext":
                    return self.__bits_ext(node, obj.bits_ir)
                case _:
                    assert False, "UNIMPLEMENTED"

        # Now, it's a constructor or function
        assert callable(obj)
        func = obj
        assert hasattr(node.func, "id")
        assert func.__name__ == getattr(node.func, "id")
        if func is Bool:
            return self.__bool_bit_call(node)
        if func is cat:
            return self.__cat_call(node)
        if func is rep:
            return self.__rep_call(node)
        if func is range:
            return self.__range_call(node)
        assert False, "UNIMPLEMENTED"

    def __bits_constructor(
        self, func: ast.AST, bits_type: type[Bits], args: Sequence[Any]
    ) -> IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(func, "Cannot assign to a Bits constant.")

        # Check constructor name and argument count
        assert hasattr(func, "id")
        func_name = getattr(func, "id")
        if not func_name.startswith("b") or not func_name[1:].isdigit():
            raise SRSyntaxError(
                func,
                "Use b<N>() for Bits constants, such as b2(0b01) or b8(0xFF).",
            )
        if (n_args := len(args)) != 1:
            raise SRSyntaxError(
                func,
                f"{func_name}() requires exactly one argument, got {n_args}.",
            )

        # Parse constant value
        value = self.visit(args[0])
        if not isinstance(value, int):
            raise SRSyntaxError(
                args[0],
                f"{func_name}() argument must be an integer constant.",
            )

        # Check value with Bits constructor
        try:
            bits = bits_type(value)
        except Exception as e:
            raise SRSyntaxError(args[0], f"{e}")

        # Create IR operation
        ir_result = ir_constant_op(bits.nbits, value)
        self.add_constant_expr(ir_result, bits)
        return ir_rvalue(ir_result)

    def __bits_ext(
        self, node: ast.Call, bits_ir: SignedValue | IR.Value
    ) -> IR.Value:
        assert not self.at_lhs

        # Check argument count.
        if (n_args := len(node.args)) != 1:
            raise SRSyntaxError(
                node,
                f"ext() requires exactly one argument, got {n_args}.",
            )

        # Signed or unsigned extension?
        signed = False
        if isinstance(bits_ir, SignedValue):
            signed = True
            bits_ir = bits_ir.bits_ir
        assert isinstance(bits_ir, IR.Value)

        # Check parameterized width.
        bits_width, bits_type = ir_width_and_type(bits_ir)
        if ir_is_param_int_type(bits_type):
            raise SRSyntaxError(
                node,
                "Cannot extend a value with parameterized width.",
            )
        assert bits_width > 0

        # Parse width argument.
        ext_width = self.visit(node.args[0])
        if not isinstance(ext_width, int):
            raise SRSyntaxError(
                node.args[0],
                "ext() argument must be an integer constant.",
            )
        if ext_width <= bits_width:
            raise SRSyntaxError(
                node.args[0],
                "ext() argument must be greater than "
                f"the current width {bits_width}.",
            )

        # Create IR operation.
        if signed:
            msb_ir = ir_rvalue(ir_extract_op(bits_ir, bits_width - 1, 1))
            padding_ir = ir_replicate_op(ext_width - bits_width, msb_ir)
        else:
            padding_ir = ir_constant_op(ext_width - bits_width, 0)
        ir_result = ir_concat_op(padding_ir, bits_ir)
        if self.is_constant_expr(bits_ir):
            bits = self.constant_expr_value(bits_ir)
            if signed:
                bits = bits.S
            self.add_constant_expr(ir_result, bits.ext(ext_width))
        return ir_rvalue(ir_result)

    def __bool_bit_call(self, node: ast.Call) -> IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(node, "Cannot assign to a Bool() expression.")

        # Check number of arguments
        n_args = len(node.args)
        if n_args != 1:
            raise SRSyntaxError(
                node,
                f"Bool() requires exactly one argument, got {n_args}.",
            )

        # Parse operand
        operand = self.visit(node.args[0])
        if isinstance(operand, int):
            # Fold int expr. Bool() returns a Bits1.
            return self.__int_constant(node.args[0], 1, bool(operand))

        # Check enum type.
        operand_type = ir_inner_value_type(operand)
        if ir_is_enum_type(operand_type):
            raise SRSyntaxError(
                node.args[0],
                "Enum value cannot be converted to a boolean value.",
            )

        # Create IR operation
        ir_result = ir_bool_bit_op(operand, self.int_registry)
        assert isinstance(ir_result, IR.Value)
        if self.is_constant_expr(operand):
            bits = self.constant_expr_value(operand)
            self.add_constant_expr(ir_result, Bool(bits))
        return ir_rvalue(ir_result)

    def __cat_call(self, node: ast.Call) -> ConcatLHS | IR.Value:
        # Check number of arguments.
        n_args = len(node.args)
        if n_args < 2:
            raise SRSyntaxError(
                node,
                f"cat() requires at least two arguments, got {n_args}.",
            )

        # Parse all operands.
        operands = []
        all_constant = True
        for arg in node.args:
            with self.expr_context(at_lhs=self.at_lhs, in_concat=True):
                operand = self.visit(arg)
            if isinstance(operand, int):
                raise SRSyntaxError(
                    arg,
                    "Cannot concatenate an integer constant.",
                )
            if isinstance(operand, IR.Value):
                if self.is_forced_i32_expr(operand):
                    raise SRSyntaxError(
                        arg,
                        "Cannot concatenate an integer expression.",
                    )
                operand_type = ir_inner_value_type(operand)
                if ir_is_param_int_type(operand_type):
                    raise SRSyntaxError(
                        arg,
                        "Cannot concatenate an operand "
                        "with parameterized width.",
                    )
                if ir_is_enum_type(operand_type):
                    raise SRSyntaxError(
                        arg,
                        "Cannot concatenate an enum value.",
                    )
            operands.append(operand)
            if isinstance(operand, ConcatLHS):
                all_constant = False
            elif not self.is_constant_expr(operand):
                all_constant = False

        # Create ConcatLHS for LHS concatenation.
        if self.at_lhs:
            lhs = ConcatLHS(operands)

            # Re-parse all operands as RHS expressions.
            saved_stmt_deps = self.stmt_deps
            self.stmt_deps = sr.Dependency()
            operands = []
            for arg in node.args:
                with self.expr_context(at_lhs=False, in_concat=True):
                    operand = self.visit(arg)
                assert not isinstance(operand, ConcatLHS)  # not LHS
                assert isinstance(operand, IR.Value)
                operands.append(operand)

            # Discard dependencies generated during re-parsing.
            self.stmt_deps = saved_stmt_deps

            # Create an RHS expression for SV code of ConcatLHS assignment.
            ir_result = ir_concat_op(*operands)
            lhs.rvalue = ir_rvalue(ir_result)
            return lhs

        # Create IR operation.
        ir_result = ir_concat_op(*operands)

        # Register constant expression.
        if all_constant:
            bits_list = [self.constant_expr_value(x) for x in operands]
            result = cat(*bits_list).data_bits
            self.add_constant_expr(ir_result, result)

        return ir_rvalue(ir_result)

    def __rep_call(self, node: ast.Call) -> IR.Value:
        if self.at_lhs:
            raise SRSyntaxError(node, "Cannot assign to a rep() expression.")

        # Check number of arguments.
        n_args = len(node.args)
        if n_args < 2:
            raise SRSyntaxError(
                node,
                f"rep() requires at least two arguments, got {n_args}.",
            )

        # Check argument 'count'.
        count = self.visit(node.args[0])
        if not isinstance(count, int):
            raise SRSyntaxError(
                node.args[0],
                "rep() count argument must be an integer constant.",
            )
        if count < 0:
            raise SRSyntaxError(
                node.args[0],
                "rep() count argument must be non-negative.",
            )

        # Parse all operands.
        operands = []
        for arg in node.args[1:]:
            operand = self.visit(arg)
            assert not isinstance(operand, ConcatLHS)
            if isinstance(operand, int):
                raise SRSyntaxError(
                    arg,
                    "Cannot replicate an integer constant.",
                )
            assert isinstance(operand, IR.Value)
            if self.is_forced_i32_expr(operand):
                raise SRSyntaxError(
                    arg,
                    "Cannot replicate an integer expression.",
                )
            operand_type = ir_inner_value_type(operand)
            if ir_is_param_int_type(operand_type):
                raise SRSyntaxError(
                    arg,
                    "Cannot replicate an operand with parameterized width.",
                )
            if ir_is_enum_type(operand_type):
                raise SRSyntaxError(
                    arg,
                    "Cannot replicate an enum value.",
                )
            operands.append(operand)

        # Create IR operation.
        ir_result = ir_replicate_op(count, *operands)

        # Register constant expression.
        all_constant = all([self.is_constant_expr(x) for x in operands])
        if all_constant:
            bits_list = [self.constant_expr_value(x) for x in operands]
            result = rep(count, *bits_list).data_bits
            self.add_constant_expr(ir_result, result)

        return ir_rvalue(ir_result)

    def __range_call(self, node: ast.Call) -> LoopRange:
        if not self.__in_for_iter():
            raise SRSyntaxError(
                node, "range() can only be used in a for loop."
            )

        # Parse arguments.
        n_args = len(node.args)
        start: int | None = None
        stop: int | None = None
        step: int | None = None
        match n_args:
            case 1:
                stop_ir, stop = self.__range_arg(node.args[0], "upper bound")
                start_ir, start = ir_i32_op(0), 0
                step_ir, step = ir_i32_op(1), 1
            case 2:
                start_ir, start = self.__range_arg(node.args[0], "lower bound")
                stop_ir, stop = self.__range_arg(node.args[1], "upper bound")
                step_ir, step = ir_i32_op(1), 1
            case 3:
                start_ir, start = self.__range_arg(node.args[0], "lower bound")
                stop_ir, stop = self.__range_arg(node.args[1], "upper bound")
                step_ir, step = self.__range_arg(node.args[2], "step")
            case _:
                raise SRSyntaxError(
                    node,
                    f"range() requires 1 to 3 arguments, got {n_args}.",
                )

        # Check start argument.
        if isinstance(start, int) and start < 0:
            raise SRSyntaxError(
                node.args[0],
                "range() lower bound must be non-negative.",
            )

        # Check stop argument.
        stop_node = node.args[1] if n_args > 1 else node.args[0]
        if isinstance(stop, int):
            if n_args == 1 and stop <= 0:
                raise SRSyntaxError(
                    stop_node, "range() count must be positive."
                )
            elif isinstance(start, int) and stop <= start:
                raise SRSyntaxError(
                    stop_node,
                    "range() upper bound must be greater than lower bound.",
                )

        # Check step argument.
        if isinstance(step, int) and step <= 0:
            assert n_args == 3
            raise SRSyntaxError(node.args[2], "range() step must be positive.")

        # Create LoopRange object.
        return LoopRange(start_ir, stop_ir, step_ir)

    def __range_arg(
        self, node: ast.expr, arg_name: str
    ) -> tuple[IR.Value, int | None]:
        # Parse argument.
        arg = self.visit(node)

        # Check argument type.
        arg_valid = False
        if isinstance(arg, IR.Value) and self.is_forced_i32_expr(arg):
            arg_valid = True
            arg_ir = arg
            if self.is_constant_expr(arg_ir):
                value = self.constant_expr_value(arg_ir)
                assert isinstance(value, Bits) and value.nbits == 32
                arg_value = int(value)
            else:
                # No value check for non-constant expression (loop var).
                arg_value = None
        elif isinstance(arg, int):
            arg_valid = True
            arg_value = arg
            arg_ir = ir_i32_op(arg_value)
        if not arg_valid:
            raise SRSyntaxError(
                node,
                f"range() {arg_name} must be an integer constant expression.",
            )

        return arg_ir, arg_value

    def __in_for_iter(self) -> bool:
        if len(self.node_ast_stack) < 2:
            return False
        parent = self.node_ast_stack[-2]
        leaf = self.node_ast_stack[-1]
        return isinstance(parent, ast.For) and leaf is parent.iter
