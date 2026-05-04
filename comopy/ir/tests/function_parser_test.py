# Tests for FunctionParser
#

import pytest

import comopy.spyre as sr
from comopy import Bits, Bool, cat, rep
from comopy.bits import *
from comopy.bits import b2, b3, b4, b8  # type: ignore
from comopy.ir.behavior_pass import BehaviorPass
from comopy.ir.circt_ir import ir_to_str, ir_type_name
from comopy.ir.structure_pass import StructurePass
from comopy.utils import SRSyntaxError, match_lines


def test_FunctionParser_conn_deps():
    class ConnDeps(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(4)
            s.in3 = sr.Input(4)
            # s.out1 = out1 = sr.Output(8)
            s.out1 = sr.Output(8)
            s.out2 = sr.Output(8)
            s.out3 = sr.Output(4)
            s.logic1 = sr.Logic(8)
            s.logic2 = sr.Logic(4)
            s.logic3 = sr.Logic(8)

            s.out1 @= ~s.logic1  # TODO local variable
            s.logic2 @= s.in2 ^ s.in3  # expression
            s.logic1[:4] @= s.in2 if s.in1 > 5 else s.in3  # conditional expr
            s.logic1[4:] @= s.logic1[:4]
            s.logic3 @= cat(s.in1[2:6], s.in2[:2], b2(3))  # read slice, const
            s.out2[:4] @= s.logic2  # write slice
            s.out2[4:] @= rep(4, s.logic3[7])  # read overlapped bundle
            cat(s.out3[:2], s.out3[2])[:] @= s.logic3[2:5]  # no overlap
            s.out3[3] @= 0  # to avoid incomplete driving

    top = ConnDeps()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    BehaviorPass()(tree_s)
    conns = tree.conn_blocks
    assert len(conns) == 9
    deps = conns[0].deps
    assert deps.reads == {"logic1"}
    assert deps.writes == {"out1"}
    deps = conns[1].deps
    assert deps.reads == {"in2", "in3"}
    assert deps.writes == {"logic2"}
    deps = conns[2].deps
    assert deps.reads == {"in1", "in2", "in3"}
    assert deps.writes == {"logic1"}
    deps = conns[3].deps
    assert deps.reads == {"logic1"}
    assert deps.writes == {"logic1"}
    deps = conns[4].deps
    assert deps.reads == {"in1", "in2"}
    assert deps.writes == {"logic3"}
    deps = conns[5].deps
    assert deps.reads == {"logic2"}
    assert deps.writes == {"out2"}
    deps = conns[6].deps
    assert deps.reads == {"logic3"}
    assert deps.writes == {"out2"}
    deps = conns[7].deps
    assert deps.reads == {"logic3"}
    assert deps.writes == {"out3"}
    deps = conns[8].deps
    assert deps.reads == set()
    assert deps.writes == {"out3"}


def test_FunctionParser_comb_deps():
    class CombDeps(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(4)
            s.in3 = sr.Input(4)
            s.idx = sr.Input(3)
            s.out1 = sr.Output(8)
            s.out2 = sr.Output(8)
            s.out3 = sr.Output(4)
            s.logic1 = sr.Logic(8)
            s.logic2 = sr.Logic(4)
            s.logic3 = sr.Logic(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.logic1 /= cat(s.in2, s.in3)  # concatenation
            s.logic2 /= s.in2 ^ s.in3  # expression
            s.logic3 /= cat(s.in1[2:6], s.in2[:2], b2(3))  # read slice, const
            s.out1 /= 0
            s.out1[s.idx] /= ~s.logic1[0]  # read at LHS
            s.out2[:4] /= s.logic2  # write slice
            s.out2[4:] /= rep(4, s.logic3[7])  # read overlapped bundle
            cat(s.out3[:2], s.out3[2])[:] /= s.logic3[2:5]  # no overlap

    top = CombDeps()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    BehaviorPass()(tree_s)
    blocks = tree.comb_blocks
    assert blocks[0].func.__name__ == "update"
    deps = blocks[0].deps
    assert deps.reads == {"in1", "in2", "in3", "idx"}
    assert deps.writes == {
        "out1",
        "out2",
        "out3",
        "logic1",
        "logic2",
        "logic3",
    }


def test_FunctionParser_if_deps():
    class IfDeps(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(4)
            s.sel = sr.Input()
            s.out1 = sr.Output(8)
            s.out2 = sr.Output(4)
            s.logic1 = sr.Logic(8)
            s.logic2 = sr.Logic(4)

        @sr.comb
        def update(s):  # pragma: no cover
            if s.sel:
                s.logic1 /= s.in1
                s.out1 /= s.logic1
            else:
                s.logic2 /= s.in2
                s.out2 /= s.logic2

    top = IfDeps()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    BehaviorPass()(tree_s)
    blocks = tree.comb_blocks
    assert blocks[0].func.__name__ == "update"
    deps = blocks[0].deps
    assert deps.reads == {"in1", "in2", "sel"}
    assert deps.writes == {"out1", "out2", "logic1", "logic2"}


def test_FunctionParser_case_deps():
    class CaseDeps(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(4)
            s.sel = sr.Input(2)
            s.out1 = sr.Output(8)
            s.out2 = sr.Output(4)
            s.logic1 = sr.Logic(8)
            s.logic2 = sr.Logic(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out1 /= 0
            match s.sel:
                case 0:
                    s.logic1 /= s.in1
                    s.out1 /= s.logic1
                case 1:
                    s.logic2 /= s.in2
                    s.out2 /= s.logic2
                case 2:
                    s.logic1 /= cat(s.in2, b4(3))
                    s.out1 /= s.logic1
                case _:
                    s.logic2 /= 0
                    s.out2 /= s.logic2

    top = CaseDeps()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    BehaviorPass()(tree_s)
    blocks = tree.comb_blocks
    assert blocks[0].func.__name__ == "update"
    deps = blocks[0].deps
    assert deps.reads == {"in1", "in2", "sel"}
    assert deps.writes == {"out1", "out2", "logic1", "logic2"}


def test_FunctionParser_seq_block_edges():
    class RawTop(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.rst1 = sr.Input()
            s.rst2 = sr.Input()
            s.reg = sr.Logic(8)

        @sr.seq
        def update_seq(s, posedge="clk", negedge=("rst1", "rst2")):
            if (~s.rst1) | (~s.rst2):
                s.reg <<= 0
            else:
                s.reg <<= 42

    SV_always = "    sv.always posedge %clk, negedge %rst1, negedge %rst2 {\n"

    top = RawTop()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    tree_b = BehaviorPass()(tree_s)
    assert tree_s is tree
    assert tree_b is tree_s
    assert len(tree_b.seq_blocks) == 1
    block = tree_b.seq_blocks[0]
    assert block.edges.pos_edges == ["clk"]
    assert block.edges.neg_edges == ["rst1", "rst2"]

    assert ir_type_name(tree_b.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    bir_str = ir_to_str(tree_b.ir_top)
    assert match_lines(bir_str, SV_always)


def test_FunctionParser_seq_deps():
    class SeqDeps(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input(1)
            s.rst_n = sr.Input(1)
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(4)
            s.out1 = sr.Output(8)
            s.out2 = sr.Output(4)
            s.reg1 = sr.Logic(8)
            s.reg2 = sr.Logic(4)

        @sr.seq
        def update(s, posedge="clk", negedge="rst_n"):  # pragma: no cover
            s.reg1 <<= s.in1
            s.reg2 <<= s.in2
            s.out1 <<= s.reg1
            s.out2 <<= s.reg2

    top = SeqDeps()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    BehaviorPass()(tree_s)
    blocks = tree.seq_blocks
    assert blocks[0].func.__name__ == "update"
    deps = blocks[0].deps
    assert deps.reads == {"clk", "rst_n", "in1", "in2"}
    assert deps.writes == {"out1", "out2", "reg1", "reg2"}
    edges = blocks[0].edges
    assert edges.pos_edges == ["clk"]
    assert edges.neg_edges == ["rst_n"]


def test_FunctionParser_struct_deps():
    class StructDeps(sr.RawModule):
        class Struct(sr.PackedStruct):
            a = sr.Logic(8)
            b = sr.Logic(4)

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(4)
            s.out1 = sr.Output(8)
            s.out2 = sr.Output(4)
            s.s1 = s.Struct()
            s.s2 = s.Struct()
            s.s1 @= s.s2
            s.s2.a @= s.in1
            s.s2.b @= s.in2

        @sr.comb
        def update(s):  # pragma: no cover
            s.out1 /= s.s1.a
            s.out2 /= s.s1.b

    top = StructDeps()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    BehaviorPass()(tree_s)

    conns = tree.conn_blocks
    assert len(conns) == 3
    # Connection 0: s.s1 @= s.s2
    deps = conns[0].deps
    assert deps.reads == {"s2"}
    assert deps.writes == {"s1"}
    # Connection 1: s.s2.a @= s.in1
    deps = conns[1].deps
    assert deps.reads == {"in1"}
    assert deps.writes == {"s2"}
    # Connection 2: s.s2.b @= s.in2
    deps = conns[2].deps
    assert deps.reads == {"in2"}
    assert deps.writes == {"s2"}

    blocks = tree.comb_blocks
    assert blocks[0].func.__name__ == "update"
    deps = blocks[0].deps
    assert deps.reads == {"s1"}
    assert deps.writes == {"out1", "out2"}


def _check_error(top: sr.RawModule, error: str):
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    with pytest.raises(SRSyntaxError, match=error):
        BehaviorPass()(tree_s)


#
# Sort test cases in the order of exceptions in the source code
#


def test_FunctionParser_driving_errors():
    class UndrivenOutput(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

    _check_error(UndrivenOutput(), r"UndrivenOutput, .* 'out' is not driven")

    class UndrivenConn(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.temp = sr.Logic(8)
            s.out @= s.in_ + s.temp

    _check_error(UndrivenConn(), r"build_all\(\), 'temp' is not driven")

    class UndrivenComb(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.temp = sr.Logic(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ + s.temp

    _check_error(UndrivenComb(), r"update\(\), 'temp' is not driven")

    class UndrivenSeq(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.temp = sr.Logic(8)

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.out <<= s.in_ + s.temp

    _check_error(UndrivenSeq(), r"update_ff\(\), 'temp' is not driven")

    class Sub(sr.RawModule):
        @sr.build
        def build_all(s):
            s.din = sr.Input(8)
            s.en = sr.Input()
            s.dout = sr.Output(8)
            s.dout @= s.din

    class UndrivenInstPort(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.sub = Sub(en=1, dout=s.out)

    _check_error(UndrivenInstPort(), r"sub, 'sub.din' is not driven")


def test_FunctionParser_port_connection_errors():
    # Incomplete driving in port connection
    class Sub(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)
            s.out @= s.in_

    class IncompleteDrive(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(4)
            s.in2 = sr.Input(4)
            s.out = sr.Output(8)
            s.sub = Sub(s.in1, s.out[:4])

    _check_error(IncompleteDrive(), r"Signal 'out' is not fully driven")

    # Incomplete driving port in port connection
    class Swap(sr.RawModule):
        @sr.build
        def build_all(s):
            s.data = sr.Input(8)
            s.out = sr.Output(8)
            s.out @= cat(s.data[4:], s.data[:4])

    class IncompleteDrivePort(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output(8)
            s.swap = Swap(out=s.out)
            s.sub = Sub(s.in1[:4], s.swap.data[:4])

    _check_error(IncompleteDrivePort(), r"'swap.data' is not fully driven")


def test_FunctionParser_connection_errors():
    # SPYRE assembler performs width and multi-drive checks.
    # Test cases not handled by the assembler.

    # Connect from boolean AND
    class ConnectBoolAnd(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output(8)
            s.out @= s.in1 and s.in2

    _check_error(ConnectBoolAnd(), r"Boolean 'and' requires Bool\(\)")

    # Connect from boolean OR
    class ConnectBoolOr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output(8)
            s.out @= s.in1 or s.in2

    _check_error(ConnectBoolOr(), r"Boolean 'or' requires Bool\(\)")

    # Connect from boolean OR with integer
    class ConnectBoolOrInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()
            s.out @= s.in1 or 5

    _check_error(ConnectBoolOrInt(), r"Boolean 'or' requires Bool\(\)")

    # Connect with variable index on LHS
    class ConnectVarIndex(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.idx = sr.Input(3)
            s.out = sr.Output(8)
            s.out[s.idx] @= s.in_[0]

    _check_error(ConnectVarIndex(), r"\(@=\) requires constant index")

    # Connect with variable start index in part-select on LHS
    class ConnectVarStartIndex(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.idx = sr.Input(3)
            s.out = sr.Output(8)
            s.out[s.idx, 4] @= s.in_[:4]

    _check_error(ConnectVarStartIndex(), r"\(@=\) requires constant start")

    # Connect with expression index on LHS
    class ConnectExprIndex(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.idx1 = sr.Input(2)
            s.idx2 = sr.Input(2)
            s.out = sr.Output(8)
            s.out[s.idx1 + s.idx2] @= s.in_[0]

    _check_error(ConnectExprIndex(), r"\(@=\) requires constant index")

    # Connect with incomplete driving
    class IncompleteDrive(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.out[:4] @= s.in_[:4]

    _check_error(IncompleteDrive(), r"not fully driven")

    # Connect with incomplete driving for cat() as LHS
    class IncompleteDriveConcat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out1 = sr.Output(4)
            s.out2 = sr.Output(4)
            cat(s.out1[:2], s.out2)[:] @= s.in_[:6]

    _check_error(IncompleteDriveConcat(), r"not fully driven")

    # Connect vector to enum
    class ConnectVecToEnum(sr.RawModule):
        class Enum(sr.EnumBase):
            A = sr.AUTO
            B = sr.AUTO
            C = sr.AUTO

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.enum = s.Enum()
            s.enum @= s.in_

    _check_error(ConnectVecToEnum(), r"Enum assignment requires the same enum")

    # Connect from different enum types
    class ConnectDiffEnum(sr.RawModule):
        class Enum1(sr.EnumBase):
            A = sr.AUTO
            B = sr.AUTO

        class Enum2(sr.EnumBase):
            X = sr.AUTO
            Y = sr.AUTO

        @sr.build
        def build_all(s):
            s.enum1 = s.Enum1()
            s.enum2 = s.Enum2()
            s.enum1 @= s.enum2

    _check_error(ConnectDiffEnum(), r"Enum assignment requires the same enum")

    # Connect from mismatched parameterized width
    class MismatchedParamWidth(sr.RawModule):
        N = sr.ModuleParam(8)
        M = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(s.N)
            s.out = sr.Output(s.M)
            s.out @= s.in_

    _check_error(MismatchedParamWidth(), r"Parameterized width mismatch")


def test_FunctionParser_comb_block_errors():
    # No self argument
    class NoSelf(sr.RawModule):
        @sr.comb
        def update():  # pragma: no cover
            ...

    _check_error(NoSelf(), r"@comb block must take exactly one 'self'")

    # Bad arguments
    class VarArgs(sr.RawModule):
        @sr.comb
        def update(s, *args):  # pragma: no cover
            ...

    _check_error(VarArgs(), r"cannot use \*args or \*\*kwargs")

    class KwOnlyArgs(sr.RawModule):
        @sr.comb
        def update(s, *, a, b):  # pragma: no cover
            ...

    _check_error(KwOnlyArgs(), r"cannot use \*args or \*\*kwargs")

    # Default self argument
    class DefaultSelf(sr.RawModule):
        @sr.comb
        def update(self=0):  # pragma: no cover
            ...

    _check_error(DefaultSelf(), r"'self' .* cannot have a default value")


def test_FunctionParser_seq_block_errors():
    # No self argument
    class NoSelf(sr.RawModule):
        @sr.seq
        def update_ff():  # pragma: no cover
            ...

    _check_error(NoSelf(), r"@seq block must have a 'self' argument")

    # Too many arguments
    class TooManyArgs(sr.RawModule):
        @sr.seq
        def update_ff(s, a, b, c):  # pragma: no cover
            ...

    _check_error(TooManyArgs(), r"must have at most 3 arguments:")

    # Bad arguments
    class VarArgs(sr.RawModule):
        @sr.seq
        def update(s, *args):  # pragma: no cover
            ...

    _check_error(VarArgs(), r"cannot use \*args or \*\*kwargs")

    class KwOnlyArgs(sr.RawModule):
        @sr.seq
        def update(s, *, a, b):  # pragma: no cover
            ...

    _check_error(KwOnlyArgs(), r"cannot use \*args or \*\*kwargs")

    # Default self argument
    class DefaultSelf(sr.RawModule):
        @sr.seq
        def update(self=0):  # pragma: no cover
            ...

    _check_error(DefaultSelf(), r"'self' .* cannot have a default value")

    # Bad self argument
    class BadSelf(sr.RawModule):
        @sr.seq
        def update_ff(negedge):  # pragma: no cover
            ...

    _check_error(BadSelf(), r"@seq block the first argument must be 'self'")

    # No edge argument
    class NoEdge(sr.RawModule):
        @sr.seq
        def update_ff(s):  # pragma: no cover
            ...

    _check_error(NoEdge(), r"requires at least one edge argument")


def test_FunctionParser_seq_block_edge_errors():
    # Not edge argument
    class NotEdgeArg1(sr.RawModule):
        @sr.seq
        def update_ff(s, a):  # pragma: no cover
            ...

    _check_error(NotEdgeArg1(), r"should be 'posedge' or 'negedge'")

    class NotEdgeArg2(sr.RawModule):
        @sr.seq
        def update_ff(s, negedge="in", a=0):  # pragma: no cover
            ...

    _check_error(NotEdgeArg2(), r"should be 'posedge' or 'negedge'")

    # No value for edge argument
    class NoValueEdgeArg1(sr.RawModule):
        @sr.seq
        def update_ff(s, posedge):  # pragma: no cover
            ...

    _check_error(NoValueEdgeArg1(), r"'posedge' must be a signal .* tuple")

    class NoValueEdgeArg2(sr.RawModule):
        @sr.seq
        def update_ff(s, negedge, posedge):  # pragma: no cover
            ...

    _check_error(NoValueEdgeArg2(), r"'negedge' must be a signal .* tuple")

    # Wrong type for edge argument
    class WrongTypeEdge(sr.RawModule):
        @sr.seq
        def update_ff(s, negedge=["rst"]):  # pragma: no cover
            ...

    _check_error(WrongTypeEdge(), r"'negedge' must be a string or tuple")

    # Empty string for edge argument
    class EmptyStrEdge(sr.RawModule):
        @sr.seq
        def update_ff(s, negedge=""):  # pragma: no cover
            ...

    _check_error(EmptyStrEdge(), r"'negedge' cannot be an empty string")

    # Not string for edge argument
    class NotStrEdge(sr.RawModule):
        @sr.seq
        def update_ff(s, posedge=0):  # pragma: no cover
            ...

    _check_error(NotStrEdge(), r"'posedge' must be a string or tuple")

    # Auto edge conflicts
    class AutoPosEdgeConflict(sr.RawModule):
        _auto_pos_edges = ("clk",)

        @sr.build
        def build_all(s):
            s.data = sr.Logic()

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.data <<= 1

    _check_error(AutoPosEdgeConflict(), r"'clk' is already an automatic edge")

    class AutoNegEdgeConflict(sr.RawModule):
        _auto_neg_edges = ("rst_n",)

        @sr.build
        def build_all(s):
            s.data = sr.Logic()

        @sr.seq
        def update_ff(s, negedge="rst_n"):  # pragma: no cover
            s.data <<= 0

    _check_error(AutoNegEdgeConflict(), r"'rst_n' is already an automatic")

    # Empty tuple for edge argument
    class EmptyTupleEdge(sr.RawModule):
        @sr.seq
        def update_ff(s, negedge=(), posedge=()):  # pragma: no cover
            ...

    _check_error(EmptyTupleEdge(), r"'posedge' cannot be an empty tuple")

    # Not string tuple for edge argument
    class NotStrTupleEdge(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()

        @sr.seq
        def update_ff(s, negedge=("clk", 0)):  # pragma: no cover
            ...

    _check_error(NotStrTupleEdge(), r"'negedge' must be a string or tuple")

    class NestedTupleEdge(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.rst = sr.Input()

        @sr.seq
        def update_ff(s, posedge=(("clk",), "rst")):  # pragma: no cover
            ...

    _check_error(NestedTupleEdge(), r"'posedge' must be a string or tuple")

    # Auto edge conflicts in tuple
    class AutoEdgeTupleConflict(sr.RawModule):
        _auto_pos_edges = ("clk",)
        _auto_neg_edges = ("rst_n",)

        @sr.build
        def build_all(s):
            s.clk2 = sr.Input()
            s.data = sr.Logic()

        @sr.seq
        def update_ff(
            s, posedge=("clk", "clk2"), negedge="rst_n"
        ):  # pragma: no cover
            s.data <<= 1

    _check_error(AutoEdgeTupleConflict(), r"'clk' is already an automatic")

    # Duplicate signal in edge tuple
    class DupEdgeTuple(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk1 = sr.Input()
            s.clk2 = sr.Input()
            s.data = sr.Logic()

        @sr.seq
        def update_ff(s, posedge=("clk1", "clk2", "clk1")):  # pragma: no cover
            s.data <<= 1

    _check_error(DupEdgeTuple(), r"'clk1' appears multiple times in posedge")

    # Undefined signal for edge argument
    class UndefSignalEdge(sr.RawModule):
        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            ...

    _check_error(UndefSignalEdge(), r"Signal 'clk' not found")

    class UndefSignalTupleEdge(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()

        @sr.seq
        def update_ff(s, negedge=("clk", "rst")):  # pragma: no cover
            ...

    _check_error(UndefSignalTupleEdge(), r"Signal 'rst' not found")

    # Not signal for edge argument
    class NotSignalEdge(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = 0

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            ...

    _check_error(NotSignalEdge(), r"NotSignalEdge, 'clk' is not a signal")

    # Not port for edge argument
    class NotPortEdge(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Logic()

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            ...

    _check_error(NotPortEdge(), r"'clk' must be a 1-bit input port")

    # Not input port for edge argument
    class OutPortEdge(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.rst = sr.Output()

        @sr.seq
        def update_ff(s, negedge=("clk", "rst")):  # pragma: no cover
            ...

    _check_error(OutPortEdge(), r"'rst' must be a 1-bit input port")

    # Not scalar signal for edge argument
    class NotScalarEdge(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input(8)

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            ...

    _check_error(NotScalarEdge(), r"'clk' must be a 1-bit input port")


def test_FunctionParser_nested_errors():
    # Nested function
    class NestedFunc(sr.RawModule):
        @sr.comb
        def update(s):
            def nested():  # pragma: no cover
                ...

    _check_error(NestedFunc(), r"Nested functions are not supported")

    # Nested class
    class NestedClass(sr.RawModule):
        @sr.comb
        def update(s):
            class Inner:  # pragma: no coverG
                ...

    _check_error(NestedClass(), r"Nested classes are not supported")


def test_FunctionParser_Assign_errors():
    # Assignment in seq block
    class SeqAssign(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.in1 = sr.Input()
            s.out = sr.Output()

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.out = s.in1

    _check_error(SeqAssign(), r"Wrong .* @seq .*\.update_ff\(\)")

    # Assignment in comb block
    class CombAssign(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out = s.in1

    _check_error(CombAssign(), r"Wrong .* @comb .*\.update\(\)")


def test_FunctionParser_AugAssign_op_errors():
    # Wrong assignment in seq block
    class SeqBadAssign(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.in1 += s.in2

    _check_error(SeqBadAssign(), r"Wrong .* @seq .*\.update_ff\(\)")

    # Blocking assignment in seq block
    class SeqBA(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.in1 /= s.in2

    _check_error(SeqBA(), r"Wrong .* @seq .*\.update_ff\(\)")

    # Connection in seq block
    class SeqConnect(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.in1 = sr.Input()
            s.out = sr.Output()

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.out @= s.in1

    _check_error(SeqConnect(), r"Wrong .* @seq .*\.update_ff\(\)")

    # Wrong assignment in comb block
    class CombBadAssign(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            s.in1 += s.in2

    _check_error(CombBadAssign(), r"Wrong .* @comb .*\.update\(\)")

    # Non-blocking assignment in comb block
    class CombNBA(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            s.in1 <<= s.in2

    _check_error(CombNBA(), r"Wrong .* @comb .*\.update\(\)")

    # Connection in comb block
    class CombConnect(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out @= s.in1

    _check_error(CombConnect(), r"Wrong .* @comb .*\.update\(\)")


def test_FunctionParser_AugAssign_type_errors():
    # Assign vector to enum
    class AssignVecToEnum(sr.RawModule):
        class Enum(sr.EnumBase):
            A = sr.AUTO
            B = sr.AUTO
            C = sr.AUTO

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.enum /= s.in_

    _check_error(AssignVecToEnum(), r"Enum assignment requires the same enum")

    # Assign from different enum types
    class AssignDiffEnum(sr.RawModule):
        class Enum1(sr.EnumBase):
            A = sr.AUTO
            B = sr.AUTO

        class Enum2(sr.EnumBase):
            X = sr.AUTO
            Y = sr.AUTO

        @sr.build
        def build_all(s):
            s.enum1 = s.Enum1()
            s.enum2 = s.Enum2()

        @sr.comb
        def update(s):  # pragma: no cover
            s.enum1 /= s.enum2

    _check_error(AssignDiffEnum(), r"Enum assignment requires the same enum")

    # Connect from mismatched parameterized width
    class MismatchedParamWidth(sr.RawModule):
        N = sr.ModuleParam(8)
        M = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(s.N)
            s.out = sr.Output(s.M)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_

    _check_error(MismatchedParamWidth(), r"Parameterized width mismatch")


def test_FunctionParser_AugAssign_width_errors():
    # Integer is too large
    class LargeInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 256

    _check_error(LargeInt(), r"is too wide for 8 bits")

    # Integer is too small
    class SmallInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= -129

    _check_error(SmallInt(), r"is too wide for 8 bits")

    # Width mismatch in comb block
    class CombWidthMismatch(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1

    _check_error(CombWidthMismatch(), r" Width mismatch: Bits4 /= Bits8")

    # Width mismatch in seq block
    class SeqWidthMismatch(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.in1 = sr.Input(8)
            s.out = sr.Output(4)

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.out <<= s.in1

    _check_error(SeqWidthMismatch(), r" Width mismatch: Bits4 <<= Bits8")

    # Inferred width of expression
    class InferredWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (-1 ^ ~255) + s.in1

    _check_error(InferredWidth(), r" Width mismatch: Bits4 /= Bits8")

    # Width of boolean NOT
    class WidthBoolNot(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= not s.in_

    _check_error(WidthBoolNot(), r"Width mismatch: Bits8 /= Bits1")

    # Boolean expression
    class BoolExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 and s.in2

    _check_error(BoolExpr(), r"Boolean 'and' requires Bool\(\)")

    # Width of RHS cat()
    class WidthConcatRHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.a = sr.Input(4)
            s.b = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= cat(s.a, s.b)

    _check_error(WidthConcatRHS(), r" Width mismatch: Bits4 /= Bits8")

    # Width of LHS cat()
    class WidthConcatLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.a = sr.Output(4)
            s.b = sr.Output(4)
            s.in1 = sr.Input(4)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.a, s.b)[:] /= s.in1

    _check_error(WidthConcatLHS(), r" Width mismatch: Bits8 /= Bits4")


def test_FunctionParser_AugAssign_drive_errors():
    # Driven by @=, /=
    class ConnComb(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)
            s.out @= 0

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_**2

    _check_error(ConnComb(), r"'out' has been driven by @= in build_all")

    # Driven by port, /=
    class PortComb(sr.RawModule):
        class Sub(sr.RawModule):
            @sr.build
            def build_sub(s):
                s.data = sr.Input(4)
                s.result = sr.Output(8)
                s.result @= cat(s.data, s.data)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)
            s.sub = PortComb.Sub(data=s.in_, result=s.out)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_**2

    _check_error(PortComb(), r"'out' has been driven by @= in build_all")

    # Driven by @=, <<=
    class ConnSeq(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)
            s.out @= 0

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.out <<= s.in_**2

    _check_error(ConnSeq(), r"'out' has been driven by @= in build_all")

    # Driven by /=, /=
    class CombComb(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update1(s):  # pragma: no cover
            s.out /= 0

        @sr.comb
        def update2(s):  # pragma: no cover
            s.out /= s.in_**2

    _check_error(CombComb(), r"'out' has been driven by /= in update1")

    # Driven by /=, <<=
    class CombSeq(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 0

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.out <<= s.in_**2

    _check_error(CombSeq(), r"'out' has been driven by /= in update")

    # Driven by <<=, <<=
    class SeqSeq(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.seq
        def update_ff1(s, posedge="clk"):  # pragma: no cover
            s.out <<= 0

        @sr.seq
        def update_ff2(s, posedge="clk"):  # pragma: no cover
            s.out <<= s.in_**2

    _check_error(SeqSeq(), r"'out' has been driven by <<= in update_ff1")

    # Driven by <<=, /=
    class SeqComb(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            s.out <<= 0

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_**2

    _check_error(SeqComb(), r"'out' has been driven by /= in update")

    # Driven by @=, /= with cat() LHS
    class ConnCombConatLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out1 = sr.Output(4)
            s.out2 = sr.Output(4)
            s.out2 @= 0

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out1, s.out2)[:] /= s.in_**2

    _check_error(ConnCombConatLHS(), r"'out2' .* driven by @= in build_all")

    # Driven by @=, <<= with cat() LHS
    class ConnSeqConcatLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.clk = sr.Input()
            s.in_ = sr.Input(4)
            s.out1 = sr.Output(4)
            s.out2 = sr.Output(4)
            s.out1 @= 0

        @sr.seq
        def update_ff(s, posedge="clk"):  # pragma: no cover
            cat(s.out1, s.out2)[:] <<= s.in_**2

    _check_error(ConnSeqConcatLHS(), r"'out1' .* driven by @= in build_all")


class StateEnum(sr.EnumBase):
    S0 = sr.AUTO
    S1 = sr.AUTO
    S2 = sr.AUTO


class ValueEnum(sr.EnumBase):
    V0 = 0
    V1 = 1
    V2 = 2


def test_FunctionParser_Match_errors():
    # Integer subject
    class IntSubject(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match 123 & 3:
                case 0:
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(IntSubject(), r"Match subject cannot be a constant")

    # Bits subject
    class BitsSubject(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match b4(10) + b4(5):
                case 0:
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(BitsSubject(), r"Match subject cannot be a constant")

    # Global constant subject
    class GlobalConstSubject(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            match CONST_INT + 2:
                case 0:
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(GlobalConstSubject(), r"Match subject cannot be a constant")

    # Enum constant subject
    class EnumConstSubject(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = StateEnum().input()
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match StateEnum.S1:
                case StateEnum.S0:
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(EnumConstSubject(), r"Match subject cannot be an enum const")

    # MatchAs: Variable capture with name only
    class CaptureWildcard(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0:
                    s.out /= 0
                case _ as x:
                    s.out /= 1

    _check_error(CaptureWildcard(), r"Variable capture.*not supported")

    # MatchAs: Variable capture with pattern
    class CaptureValue(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0:
                    s.out /= 0
                case 1 as x:
                    s.out /= 1
                case _:
                    s.out /= 2

    _check_error(CaptureValue(), r"Variable capture.*not supported")

    # MatchClass: Bits type pattern
    class BitsPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case b2(0):  # type: ignore
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(BitsPattern(), r"must be an integer or a bit pattern")

    # MatchSingleton: Boolean pattern
    class BoolPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case False:
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(BoolPattern(), r"must be an integer or a bit pattern")

    # MatchSequence: List pattern
    class ListPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case [1, 2]:  # noqa: E211
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(ListPattern(), r"must be an integer or a bit pattern")

    # MatchMapping: Dict pattern
    class DictPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case {0: 1}:
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(DictPattern(), r"must be an integer or a bit pattern")

    # MatchOr: OR pattern
    class OrPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0 | 1:
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(OrPattern(), r"must be an integer or a bit pattern")


def test_FunctionParser_Match_enum_errors():
    # Guard in match case
    class GuardPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = StateEnum().input()
            s.enable = sr.Input()
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case StateEnum.S0 if s.enable:
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(GuardPattern(), r"Guards in match cases are not supported")

    # IR.Value pattern
    class IRValuePattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = StateEnum().input()
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case s.in_:
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(IRValuePattern(), r"must be a constant of enum 'StateEnum'")

    # Different enum types
    class DiffEnumPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = StateEnum().input()
            s.out = sr.Output(2)
            s.tmp = ValueEnum()

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case ValueEnum.V0:
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(DiffEnumPattern(), r"not match the subject enum 'StateEnum'")

    # Pass followed by statements in default case
    class DefaultPassOther(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = ValueEnum().input()
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case ValueEnum.V0:
                    s.out /= 0
                case _:
                    pass
                    s.out /= 1

    _check_error(DefaultPassOther(), r"empty default .* another statement")

    # Integer pattern for enum subject
    class IntPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = StateEnum().input()
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0:
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(IntPattern(), r"must be a constant of enum 'StateEnum'")

    # String pattern for enum subject
    class StrPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = StateEnum().input()
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case "0?":
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(StrPattern(), r"must be a constant of enum 'StateEnum'")

    # MatchClass: Bits type pattern
    class BitsPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = StateEnum().input()
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case b2(0):  # type: ignore
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(BitsPattern(), r"must be a constant of enum 'StateEnum'")

    # MatchSingleton, MatchSequence, ...: tested in Match_errors

    # Missing enum field
    class MissingEnum(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = StateEnum().input()
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case StateEnum.S0:
                    s.out /= 0
                case StateEnum.S1:
                    s.out /= 1

    _check_error(MissingEnum(), r"must cover .* 2-bit enum 'StateEnum'")
    _check_error(MissingEnum(), r"- Missing 2 patterns")

    # Miss default
    class MissingDefault(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = StateEnum().input()
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case StateEnum.S0:
                    s.out /= 0
                case StateEnum.S1:
                    s.out /= 1
                case StateEnum.S2:
                    s.out /= 2

    _check_error(MissingDefault(), r"must cover .* 2-bit enum 'StateEnum'")


def test_FunctionParser_Match_bit_pattern_errors():
    # Guard in match case
    class GuardPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.enable = sr.Input(1)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0 if s.enable:
                    s.out /= 0
                case _:
                    s.out /= 1

    _check_error(GuardPattern(), r"Guards in match cases are not supported")

    # Bad integer width
    class BadIntWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 4:
                    s.out /= 0
                case 1:
                    s.out /= 1
                case _:
                    s.out /= 2

    _check_error(BadIntWidth(), r"4 \(0x4\) is too wide for 2 bits")

    # Empty pattern string
    class EmptyPatternStr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case "":
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(EmptyPatternStr(), r"Empty bit pattern")

    # Empty bit pattern
    class EmptyBitPattern(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case "__":
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(EmptyBitPattern(), r"Empty bit pattern")

    # Invalid bit pattern
    class InvalidBitPat1(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case "10X2":
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(InvalidBitPat1(), r"Invalid bit pattern '10X2'")

    class InvalidBitPat2(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case "10 11":
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(InvalidBitPat2(), r"Invalid bit pattern '10 11'")

    class InvalidBitPat3(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case "10_1z":
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(InvalidBitPat3(), r"Invalid bit pattern '10_1z'")

    # Bad bit pattern width
    class BadBitPatWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case "10?01":
                    s.out /= 0
                case _:
                    s.out /= 2

    _check_error(BadBitPatWidth(), r"width mismatch: expected 4, got 5")

    # Pass followed by statements in default case
    class DefaultPassOther(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0:
                    s.out /= 0
                case _:
                    pass
                    s.out /= 1

    _check_error(DefaultPassOther(), r"empty default .* another statement")


def test_FunctionParser_Match_bit_complete_errors():
    # Duplicate integer pattern
    class DupInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0:
                    s.out /= 0
                case 1:
                    s.out /= 1
                case 1:
                    s.out /= 2

    _check_error(DupInt(), r"Duplicate pattern 1 in match statement")

    # Miss 1 pattern
    class Miss1Int(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0:
                    s.out /= 0
                case 1:
                    s.out /= 2
                case 3:
                    s.out /= 3

    _check_error(Miss1Int(), r"- Missing 1 patterns: 2")

    # Miss 3 patterns
    class Miss3Int(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0:
                    s.out /= 0

    _check_error(Miss3Int(), r"- Missing 3 patterns: 1, 2, 3")

    # Miss 5 patterns
    class Miss5Int(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(3)
            s.out = sr.Output(3)

        @sr.comb
        def update(s):  # pragma: no cover
            match s.in_:
                case 0:
                    s.out /= 0
                case 2:
                    s.out /= 2
                case 4:
                    s.out /= 4

    _check_error(Miss5Int(), r"- Missing 5 patterns: 1, 3, 5, \.\.\.")


GLOBAL_VAR = 1


def test_FunctionParser_For_errors():
    # Else body
    class ForElse(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(4):
                ...
            else:
                pass

    _check_error(ForElse(), r"For-else is not supported in behavioral blocks")

    # Attribute in loop variable
    class AttrLoopVar(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            for s.i in range(4):
                ...

    _check_error(
        AttrLoopVar(), r"For loop variable must be a simple identifier"
    )

    # Same loop variable for nested loops
    class SameLoopVar(sr.RawModule):
        @sr.build
        def build(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(8):
                for i in range(4):
                    s.out[i] /= i & 1

    _check_error(SameLoopVar(), r"'i' conflicts with an existing symbol")

    # Global variable as loop variable
    class GlobalLoopVar(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            for GLOBAL_VAR in range(4):
                ...

    _check_error(GlobalLoopVar(), r"'GLOBAL_VAR' conflicts with an existing")

    # b<N> as loop variable
    class BnLoopVar(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            for b7 in range(4):
                ...

    _check_error(BnLoopVar(), r"'b7' conflicts with an existing symbol")

    # System function as loop variable
    class SysFuncLoopVar(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            for range in range(4):  # noqa: F823
                ...

    _check_error(SysFuncLoopVar(), r"'range' conflicts with an existing")

    # SPYRE function as loop variable
    class SRFuncLoopVar(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            for rep in range(4):  # noqa: F402
                ...

    _check_error(SRFuncLoopVar(), r"'rep' conflicts with an existing symbol")

    # Not range()
    class ForNotRange(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            for i in [0, 1, 2, 3]:
                ...

    _check_error(ForNotRange(), r"For loop must iterate over range")

    # Break
    class ForBreak(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(4):
                if i == 2:
                    break
                ...

    _check_error(ForBreak(), r"Break statement is not supported in for loops")

    # Continue
    class ForContinue(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(4):
                if i == 2:
                    continue
                ...

    _check_error(ForContinue(), r"Continue .* not supported in for loops")


def test_FunctionParser_For_i32_var_errors():
    # Extension of loop variable
    class I32VarExt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(64)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(32):
                s.out /= i.ext(64)

    _check_error(I32VarExt(), r"No attribute 'ext' for integer expressions")

    # Attribute of loop variable
    class I32VarAttr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(32)
            s.out = sr.Output(32)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(32):
                s.out[i] /= s.in_[31 - i.S]

    _check_error(I32VarAttr(), r"No attribute 'S' for integer expressions")

    # Attribute of forced i32 expression
    class I32ExprAttr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(32)
            s.out = sr.Output(32)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(32):
                s.out[i] /= s.in_[(-i + 31).P]

    _check_error(I32ExprAttr(), r"No attribute 'P' for integer expressions")

    # Index of loop variable
    class I32VarIndex(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(32)
            s.out = sr.Output(32)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(32):
                s.out[i] /= s.in_[i[0]]

    _check_error(I32VarIndex(), r"Integer .* do not support bit-select")

    # Slice of forced i32 expression
    class I32ExprSlice(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(32)
            s.out = sr.Output(32)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(32):
                s.out[i] /= s.in_[(-i)[:5]]

    _check_error(I32ExprSlice(), r"Integer .* do not support part-select")

    # Part-select of forced i32 expression
    class I32ExprPartSel(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(32)
            s.out = sr.Output(32)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(32):
                s.out[i] /= s.in_[(-i + 31)[5, -5]]

    _check_error(I32ExprPartSel(), r"Integer .* do not support part-select")

    # forced_i32 ** constant
    class I32ExprPow(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(4):
                s.out[i] /= s.in_[(i & 3) ** 2]

    _check_error(I32ExprPow(), r"Cannot replicate an integer expression")

    # forced_i32.ext()
    class I32ExprExt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(4):
                s.out[i] /= s.in_[(i | 3).ext(33)]

    _check_error(I32ExprExt(), r"No attribute 'ext' for integer expressions")

    # cat() with forced i32 expression
    class I32ExprCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(4):
                s.out /= cat(s.in_, i + 1)

    _check_error(I32ExprCat(), r"Cannot concatenate an integer expression")

    # LHS cat() with loop variable
    class I32VarCatLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(4):
                cat(s.out, i)[:] /= s.in_

    _check_error(I32VarCatLHS(), r"Cannot concatenate an integer expression")

    # rep() with forced i32 expression
    class I32ExprRep(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(4):
                s.out /= rep(2, s.in_, i + 1)

    _check_error(I32ExprRep(), r"Cannot replicate an integer expression")


def test_FunctionParser_Constant_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, 1)[:] /= s.in_**4

    _check_error(LHSCat(), r"Cannot assign to a constant")

    # Integer is too large
    class LargeInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 256

    _check_error(LargeInt(), r"is too wide for 8 bits")

    # Integer is too small
    class SmallInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= -129

    _check_error(SmallInt(), r"is too wide for 8 bits")

    # String constant as standalone statement
    class StrOnly(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            "hello"

    _check_error(StrOnly(), r"String constants are only allowed in match")

    # String constant in assignment
    class AssignStr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= "hello"

    _check_error(AssignStr(), r"String constants are only allowed in match")

    # String constant in expression
    class StrExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ + "hello"

    _check_error(StrExpr(), r"String constants are only allowed in match")

    # Float constant
    class FloatConst(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 3.14

    _check_error(FloatConst(), r"Unsupported constant type 'float'")

    # None constant
    class NoneConst(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= None

    _check_error(NoneConst(), r"Unsupported constant type 'NoneType'")


def test_FunctionParser_Name_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, TRUE)[:] /= s.in_**4

    _check_error(LHSCat(), r"Cannot assign to Bits constant 'TRUE'")

    # Undefined symbol
    class Undefined(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= undefined

    _check_error(Undefined(), r"Undefined symbol 'undefined'")


CONST_INT = 128
CONST_BITS = b4(8)


def test_FunctionParser_Name_global_errors():
    # Integer constant in LHS cat()
    class LHSCatInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, CONST_INT)[:] /= s.in_**4

    _check_error(LHSCatInt(), r"Cannot assign to integer constant 'CONST_INT'")

    # Bits constant in LHS cat()
    class LHSCatBits(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, CONST_BITS)[:] /= s.in_**4

    _check_error(LHSCatBits(), r"Cannot assign to Bits constant 'CONST_BITS'")


def test_FunctionParser_Name_global_i32_errors():
    # Extension of integer constant
    class I32Ext(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(64)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= CONST_INT.ext(64)

    _check_error(I32Ext(), r"No attribute 'ext' for integer expressions")

    # Attribute of integer constant
    class I32Attr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(32)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 31 - CONST_INT.S

    _check_error(I32Attr(), r"No attribute 'S' for integer expressions")

    # Attribute of forced i32 expression
    class I32ExprAttr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(32)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (-CONST_INT + 31).P

    _check_error(I32ExprAttr(), r"No attribute 'P' for integer expressions")

    # Index of integer constant
    class I32Index(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= CONST_INT[0]

    _check_error(I32Index(), r"Integer .* do not support bit-select")

    # Slice of forced i32 expression
    class I32ExprSlice(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(5)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (-CONST_INT)[:5]

    _check_error(I32ExprSlice(), r"Integer .* do not support part-select")

    # Part-select of forced i32 expression
    class I32ExprPartSel(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(5)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (-CONST_INT + 31)[5, -5]

    _check_error(I32ExprPartSel(), r"Integer .* do not support part-select")

    # forced_i32 ** constant
    class I32ExprPow(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (CONST_INT & 3) ** 2

    _check_error(I32ExprPow(), r"Cannot replicate an integer expression")

    # forced_i32.ext()
    class I32ExprExt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(33)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (CONST_INT | 3).ext(33)

    _check_error(I32ExprExt(), r"No attribute 'ext' for integer expressions")

    # cat() with forced i32 expression
    class I32ExprCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= cat(s.in_, CONST_INT + 1)

    _check_error(I32ExprCat(), r"Cannot concatenate an integer expression")

    # LHS cat() with integer constant
    class I32ConstCatLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, CONST_INT)[:] /= s.in_

    _check_error(I32ConstCatLHS(), r"Cannot assign to integer constant")

    # rep() with forced i32 expression
    class I32ExprRep(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(2, s.in_, CONST_INT + 1)

    _check_error(I32ExprRep(), r"Cannot replicate an integer expression")


class Enum(sr.EnumBase):
    A = 0
    B = 1
    C = 2


def test_FunctionParser_Attribute_errors():
    # No attribute
    class NoAttr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()

        @sr.comb
        def update(s):  # pragma: no cover
            s.missing /= s.in1

    _check_error(NoAttr(), r"Attribute 'missing' not found .* NoAttr")

    # Module parameter at LHS
    class ParamLHS(sr.RawModule):
        PARAM = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.out = sr.Output(8)
            s.out @= 0

        @sr.comb
        def update(s):  # pragma: no cover
            s.PARAM /= 0

    _check_error(ParamLHS(), r"Cannot assign to module parameter 'PARAM'")

    # Local parameter at LHS
    class LocalParamLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.PARAM = sr.LocalParam(b8(8))

        @sr.comb
        def update(s):  # pragma: no cover
            s.PARAM /= 0

    _check_error(LocalParamLHS(), r"Cannot assign to local parameter 'PARAM'")

    # Unsupported attribute type
    class BadAttrType(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.num = 8

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.num

    _check_error(BadAttrType(), r"Type of attribute 'num' is not supported")

    # Attribute of forced i32 expression
    class I32Attr(sr.RawModule):
        PARAM = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.PARAM.S

    _check_error(I32Attr(), r"No attribute 'S' for integer expressions")

    # No enum member
    class NoEnumMember(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(2)
            s.enum = Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Enum.D

    _check_error(NoEnumMember(), r"Member 'D' not found in enum 'Enum'")

    # Bits property at LHS
    class PropertyLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.tmp = sr.Logic(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.tmp.S /= s.in_**2

    _check_error(PropertyLHS(), r"Cannot assign to property 'S'")

    # Bits property in LHS cat()
    class PropertyLHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)
            s.tmp = sr.Logic(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.tmp /= s.in_
            cat(s.out, s.tmp.S)[:] /= s.in_**4

    _check_error(PropertyLHSCat(), r"Cannot assign to property 'S'")

    # LHS Bits property of structure
    class StructPropertyLHS(sr.RawModule):
        class Struct(sr.PackedStruct):
            a = sr.Logic(4)
            b = sr.Logic(4)

        @sr.build
        def build_all(s):
            s.x = s.Struct()
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.x.S /= 0xFF

    _check_error(StructPropertyLHS(), r"Cannot assign to property 'S'")

    # Bits method in LHS cat()
    class MethodLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)
            s.tmp = sr.Logic(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.tmp /= s.in_
            cat(s.out, s.tmp.ext(8))[:] /= s.in_**4

    _check_error(MethodLHS(), r"Cannot assign to result of method ext\(\)")

    # LHS Bits method of structure
    class StructMethodLHS(sr.RawModule):
        class Struct(sr.PackedStruct):
            a = sr.Logic(4)
            b = sr.Logic(4)

        @sr.build
        def build_all(s):
            s.x = s.Struct()
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.x.ext(9), s.out)[:] /= 0x1FF

    _check_error(StructMethodLHS(), r"Cannot assign to .* method ext\(\)")

    # Struct field not found in a port
    class NoPortStructField(sr.RawModule):
        class PS(sr.PackedStruct):
            a = sr.Logic(4)
            b = sr.Logic(4)

        @sr.build
        def build_all(s):
            s.x = s.PS().input()
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.x.c

    _check_error(NoPortStructField(), r"Field 'c' not found in structure 'PS'")

    # Struct field not found in a variable
    class NoVarStructField(sr.RawModule):
        class PS(sr.PackedStruct):
            a = sr.Logic(4)
            b = sr.Logic(4)

        @sr.build
        def build_all(s):
            s.x = s.PS()
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.x.c

    _check_error(NoVarStructField(), r"Field 'c' not found in structure 'PS'")

    # Attribute of input port
    class InputAttr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.data_bits

    _check_error(InputAttr(), r"Cannot access attribute 'data_bits'")

    # Attribute of output port
    class OutputAttr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out.data /= s.in_

    _check_error(OutputAttr(), r"Cannot access attribute 'data'")

    # Attribute of Logic
    class LogicAttr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)
            s.logic = sr.Logic(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.logic.data_bits

    _check_error(LogicAttr(), r"Cannot access attribute 'data_bits'")

    # Submodule only
    class SubmoduleOnly(sr.RawModule):
        class Sub(sr.RawModule):
            @sr.build
            def build_sub(s):
                s.in_ = sr.Input(8)
                s.out = sr.Output(8)
                s.out @= s.in_

        @sr.build
        def build_all(s):
            s.result = sr.Output(8)
            s.sub = SubmoduleOnly.Sub(0)

        @sr.comb
        def update(s):  # pragma: no cover
            s.result /= s.sub

    _check_error(SubmoduleOnly(), r"Cannot use a submodule .* as operand")

    # Assign to input port
    class AssignInput(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.in_ /= 0xAB

    _check_error(AssignInput(), r"Cannot assign to input port 'in_'")

    # Assign to input struct port
    class AssignInputStruct(sr.RawModule):
        class Struct(sr.PackedStruct):
            a = sr.Logic(4)
            b = sr.Logic(4)

        @sr.build
        def build_all(s):
            s.in_ = s.Struct().input()

        @sr.comb
        def update(s):  # pragma: no cover
            s.in_.a /= 0xA

    _check_error(AssignInputStruct(), r"Cannot assign to input port 'in_'")


def test_FunctionParser_Attribute_submodule_errors():
    class Sub(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input()
            s.out = sr.Output()
            s.tmp = sr.Logic()
            s.out @= s.in_

    # No attribute
    class NoAttr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()
            s.sub = Sub(s.in1, s.out)

        @sr.comb
        def update(s):  # pragma: no cover
            s.sub.missing /= s.in1

    _check_error(NoAttr(), r"Attribute 'missing' not found .* 'sub'")

    # Not circuit object
    class NotCircuitObj(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()
            s.sub = Sub(s.in1)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.sub.is_module

    _check_error(NotCircuitObj(), r"'is_module' .* 'sub' is not a port")

    # Not port
    class NotPort(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()
            s.sub = Sub(s.in1)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.sub.tmp

    _check_error(NotPort(), r"'tmp' .* 'sub' is not a port")

    # Read connected port
    class ReadConnected(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()
            s.tmp = sr.Logic()
            s.sub = Sub(s.in1, s.tmp)
            s.out @= s.sub.out

    _check_error(ReadConnected(), r"access connected .* port 'sub.out'.")

    # Assign to connected port
    class AssignConnected(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()
            s.tmp = sr.Logic()
            s.sub = Sub(s.tmp, s.out)
            # Multiple drivers in assembling
            # s.sub.in_ @= s.in1

        @sr.comb
        def update(s):  # pragma: no cover
            s.sub.in_ /= s.in1

    _check_error(AssignConnected(), r"access connected .* port 'sub.in_'.")

    # Read submodule input port
    class ReadInputPort(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()
            s.sub = Sub()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.sub.in_

    _check_error(ReadInputPort(), r"read submodule input port 'sub.in_'")

    # Assign to submodule output port
    class AssignOutputPort(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()
            s.sub = Sub(s.in1)

        @sr.comb
        def update(s):  # pragma: no cover
            s.sub.out /= s.in1

    _check_error(AssignOutputPort(), r"assign to .* output port 'sub.out'")


def test_FunctionParser_Attribute_bits_property_errors():
    # Signed value only
    class SignedOnly(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.in_.S

    _check_error(SignedOnly(), r"only allowed in comparison or shift")

    # Connect from signed value
    class ConnectSigned(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.out @= s.in_.S

    _check_error(ConnectSigned(), r"only allowed in comparison or shift")

    # Assign from signed value
    class AssignSigned(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.S

    _check_error(AssignSigned(), r"only allowed in comparison or shift")

    # Attribute of signed value
    class SignedAttrS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.S.S

    _check_error(SignedAttrS(), r"only allowed in comparison or shift")

    class SignedAttrAO(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.S.AO

    _check_error(SignedAttrAO(), r"only allowed in comparison or shift")

    # Signed value as index
    class SignedIndex(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.sel = sr.Input(3)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[s.sel.S]

    _check_error(SignedIndex(), r"only allowed in comparison or shift")

    # Signed value as slice
    class SignedSlice(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b3(0).S : 4]

    _check_error(SignedSlice(), r"only allowed in comparison or shift")

    # Signed value as part-select base
    class SignedPartBase(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.sel = sr.Input(3)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[s.sel.S, 4]

    _check_error(SignedPartBase(), r"only allowed in comparison or shift")

    # Signed value as part-select width
    class SignedPartWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[7, b3(-4).S]

    _check_error(SignedPartWidth(), r"only allowed in comparison or shift")

    # Unary operation with signed value
    class UnaryOpSigned(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.out @= ~s.in_.S

    _check_error(UnaryOpSigned(), r"only allowed in comparison or shift")

    # Binary operation with signed value
    class BinOpSigned(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output(8)
            s.out @= s.in1.S + s.in2

    _check_error(BinOpSigned(), r"only allowed in comparison or shift")

    # Boolean operation with signed value
    class BoolOpSigned(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Bool(s.in1.S and s.in2)

    _check_error(BoolOpSigned(), r"only allowed in comparison or shift")

    # Conditional expression with signed value
    class CondExprSigned(sr.RawModule):
        @sr.build
        def build_all(s):
            s.sel = sr.Input()
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1.S if s.sel else s.in2

    _check_error(CondExprSigned(), r"only allowed in comparison or shift")

    # Function argument with signed value
    class FuncArgSigned(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Bool(s.in_.S)

    _check_error(FuncArgSigned(), r"only allowed in comparison or shift")


def test_FunctionParser_Attribute_array_errors():
    # At LHS
    class AtLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.mem /= s.in_

    _check_error(AtLHS(), r"cannot be used without indexing")

    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_
            cat(s.out, s.mem)[:] /= s.in_**2

    _check_error(LHSCat(), r"cannot be used without indexing")

    # Array only
    class ArrayOnly(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.mem

    _check_error(ArrayOnly(), r"cannot be used without indexing")

    # Assign from array
    class AssignArray(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem

    _check_error(AssignArray(), r"cannot be used without indexing")

    # Attribute of array
    class ArrayAttr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem.nbits

    _check_error(ArrayAttr(), r"cannot be used without indexing")

    # Array as index
    class ArrayIndex(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.mem = sr.Logic(3) @ 8
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[s.mem]

    _check_error(ArrayIndex(), r"cannot be used without indexing")

    # Array as slice
    class ArraySlice(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.mem = sr.Logic(3) @ 8
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[s.mem : 4]

    _check_error(ArraySlice(), r"cannot be used without indexing")

    # Array as part-select base
    class ArrayPartBase(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.mem = sr.Logic(3) @ 8
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[s.mem, 4]

    _check_error(ArrayPartBase(), r"cannot be used without indexing")

    # Array as part-select width
    class ArrayPartWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.mem = sr.Logic(3) @ 8
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[7, s.mem]

    _check_error(ArrayPartWidth(), r"cannot be used without indexing")

    # Unary operation with array
    class UnaryOpArray(sr.RawModule):
        @sr.build
        def build_all(s):
            s.mem = sr.Logic(8) @ 16
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= ~s.mem

    _check_error(UnaryOpArray(), r"cannot be used without indexing")

    # Binary operation with array
    class BinOpArray(sr.RawModule):
        @sr.build
        def build_all(s):
            s.mem1 = sr.Logic(8) @ 16
            s.mem2 = sr.Logic(8) @ 16
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem1 + s.mem2

    _check_error(BinOpArray(), r"cannot be used without indexing")

    # Boolean operation with array
    class BoolOpArray(sr.RawModule):
        @sr.build
        def build_all(s):
            s.mem1 = sr.Logic(8) @ 16
            s.mem2 = sr.Logic(8) @ 16
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Bool(s.mem1 and s.mem2)

    _check_error(BoolOpArray(), r"cannot be used without indexing")

    # Conditional expression with array
    class CondExprArray(sr.RawModule):
        @sr.build
        def build_all(s):
            s.sel = sr.Input()
            s.mem1 = sr.Logic(8) @ 16
            s.mem2 = sr.Logic(8) @ 16
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem1 if s.sel else s.mem2

    _check_error(CondExprArray(), r"cannot be used without indexing")

    # Function argument with array
    class FuncArgArray(sr.RawModule):
        @sr.build
        def build_all(s):
            s.mem = sr.Logic(8) @ 16
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Bool(s.mem)

    _check_error(FuncArgArray(), r"cannot be used without indexing")


def test_FunctionParser_Subscript_errors():
    # Bit-select ConcatLHS
    class IndexConcatLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out1 = sr.Output(4)
            s.out2 = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out1, s.out2)[0] /= s.in_[0]

    _check_error(IndexConcatLHS(), r"only supports complete assignment")

    # Constant part-select ConcatLHS
    class SliceConcatLHS1(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out1 = sr.Output(4)
            s.out2 = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out1, s.out2)[:7] /= s.in_

    _check_error(SliceConcatLHS1(), r"only supports complete assignment")

    class SliceConcatLHS2(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out1 = sr.Output(4)
            s.out2 = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out1, s.out2)[::1] /= s.in_

    _check_error(SliceConcatLHS2(), r"only supports complete assignment")

    class SliceConcatLHS3(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out1 = sr.Output(4)
            s.out2 = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out1, s.out2)[0:] /= s.in_

    _check_error(SliceConcatLHS3(), r"only supports complete assignment")

    # Indexed part-select ConcatLHS
    class PartSelConcatLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out1 = sr.Output(4)
            s.out2 = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out1, s.out2)[4, 4] /= s.in_

    _check_error(PartSelConcatLHS(), r"only supports complete assignment")

    # Structure slice at LHS
    class StructLHS(sr.RawModule):
        class Struct(sr.PackedStruct):
            a = sr.Logic(4)
            b = sr.Logic(4)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)
            s.st = s.Struct()
            s.st[:] @= s.in_
            s.out @= s.st.a

    _check_error(StructLHS(), r"Assigning to packed.* not support part-select")

    # Inner structure slice at LHS
    class Inner(sr.PackedStruct):
        a = sr.Logic(4)
        b = sr.Logic(4)

    class Outer(sr.PackedStruct):
        x = Inner()
        y = sr.Logic(4)

    class InnerStructLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(12)
            s.out = sr.Output(4)
            s.st = Outer()
            s.st.x[:] @= s.in_[:8]
            s.out @= s.st.x.a

    _check_error(InnerStructLHS(), r"packed .* not support part-select")


def test_FunctionParser_Subscript_array_errors():
    # Array slice operation
    class ArraySlice(sr.RawModule):
        @sr.build
        def build_all(s):
            s.addr = sr.Input(4)
            s.out = sr.Output(4)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem[4:8]

    _check_error(ArraySlice(), r"Array does not support part-select")

    # Array tuple part-select operation
    class ArrayPartSel(sr.RawModule):
        @sr.build
        def build_all(s):
            s.addr = sr.Input(4)
            s.start = sr.Input(4)
            s.out = sr.Output(4)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem[s.start, 4]

    _check_error(ArrayPartSel(), r"Array does not support part-select")

    # Integer index is out of range - upper bound
    class ArrayLargeInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem[16]

    _check_error(ArrayLargeInt(), r"Index 16 is out of range \[0, 15\]")

    # Integer index is out of range - lower bound
    class ArraySmallInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem[-1]

    _check_error(ArraySmallInt(), r"Index -1 is out of range \[0, 15\]")

    # Bits constant index is out of range
    class ArrayBadBits(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem[b8(16)]

    _check_error(ArrayBadBits(), r"Index 16 is out of range \[0, 15\]")

    # Bits constant expression index is out of range
    class ArrayBadBitsExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)
            s.mem = sr.Logic(8) @ 8

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem[b4(3) + b4(5)]

    _check_error(ArrayBadBitsExpr(), r"Index 8 is out of range \[0, 7\]")

    # Variable index width too wide for 2^n array size
    class ArrayBadVar(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)
            s.idx = sr.Input(5)
            s.mem = sr.Logic(8) @ 16

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem[s.idx]

    _check_error(ArrayBadVar(), r"width 5 is too wide for range \[0, 15\]")

    # Variable expression index width too wide for non-2^n array size
    class ArrayBadVarExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)
            s.idx1 = sr.Input(2)
            s.idx2 = sr.Input(2)
            s.mem = sr.Logic(8) @ 6  # non-2^n

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.mem[cat(s.idx1, s.idx2)]  # 4-bit index

    _check_error(ArrayBadVarExpr(), r"width 4 is too wide for range \[0, 5\]")


def test_FunctionParser_Subscript_indexable_errors():
    # Bit-select integer
    class IndexInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 0xFF[3]

    _check_error(IndexInt(), r"Value does not support bit-select")

    # Constant part-select integer
    class SliceInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 0xFF[4:7]

    _check_error(SliceInt(), r"Value does not support part-select")

    # Indexed part-select integer
    class PartSelInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 0xFF[4, 4]

    _check_error(PartSelInt(), r"Value does not support part-select")

    # Scalar input
    class ScalarInput(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input()
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[0]

    _check_error(ScalarInput(), r"Value does not support bit-select")

    # Scalar output
    class ScalarOutput(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input()
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out[:] /= s.in_

    _check_error(ScalarOutput(), r"Value does not support part-select")

    # Scalar logic
    class ScalarLogic(sr.RawModule):
        @sr.build
        def build_all(s):
            s.scalar = sr.Logic()
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.scalar[0, 1]

    _check_error(ScalarLogic(), r"Value does not support part-select")

    # Bits constant
    class BitsConst(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= b8(0xFF)[3]

    _check_error(BitsConst(), r"Value does not support bit-select")

    # Bits expression
    class BitsExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (b8(0xFF) & 0xAB)[0:4]

    _check_error(BitsExpr(), r"Value does not support part-select")

    # Vector expression
    class VecExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.vec = sr.Logic(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (~s.vec)[0, 4]

    _check_error(VecExpr(), r"Value does not support part-select")

    # Reduction
    class Reduction(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.in_ = sr.Input()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.AO[0]

    _check_error(Reduction(), r"Value does not support bit-select")

    # Concat
    class Concat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(4)
            s.in1 = sr.Input(4)
            s.in2 = sr.Input(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= cat(s.in1, s.in2)[2:6]

    _check_error(Concat(), r"Value does not support part-select")

    # Replicate
    class Replicate(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(4)
            s.in_ = sr.Input(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(2, s.in_, s.in_[:2])[2, 4]

    _check_error(Replicate(), r"Value does not support part-select")


def test_FunctionParser_Subscript_slice_errors():
    # Slice step
    class SliceStep(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out1 = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out1[::2] /= s.in1

    _check_error(SliceStep(), r"Part-select does not support slice step")

    # LHS slice of a parameterized width value
    class SliceParamedLHS(sr.RawModule):
        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.out = sr.Output(s.WIDTH)

        @sr.comb
        def update(s):
            s.out /= 0
            s.out[:4] /= -1

    _check_error(SliceParamedLHS(), r"Cannot assign .* parameterized width")

    # Lower bound is not an integer constant
    class VarLower(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.sel = sr.Input(3)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1[s.sel :]

    _check_error(VarLower(), r"Lower bound must be an integer or Bits")

    # Lower bound is out of range
    class BadLower(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.in_ = sr.Input(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[-1:9]

    _check_error(BadLower(), r"Lower bound -1 .* range of \[0, 7\]")

    # Lower bound expression is out of range
    class BadLowerExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.in_ = sr.Input(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[4 - 5 : 8]

    _check_error(BadLowerExpr(), r"Lower bound -1 .* range of \[0, 7\]")

    # Upper bound is not an integer constant
    class VarUpper(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.sel = sr.Input(3)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1[: s.sel]

    _check_error(VarUpper(), r"Upper bound must be an integer or Bits")

    # Upper bound is out of range
    class BadUpper(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.in_ = sr.Input(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[0:9]

    _check_error(BadUpper(), r"Upper bound 9 .* range of \[1, 8\]")

    # Upper bound 0
    class Upper0(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.in_ = sr.Input(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[0:0]

    _check_error(Upper0(), r"Upper bound 0 .* range of \[1, 8\]")

    # Upper bound expression is out of range
    class BadUpperExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.in_ = sr.Input(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[0 : 8 + 1]

    _check_error(BadUpperExpr(), r"Upper bound 9 .* range of \[1, 8\]")

    # Empty slice
    class EmptySlice(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.in_ = sr.Input(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[5:5]

    _check_error(EmptySlice(), r"Upper bound must be greater than lower")

    # Upper < lower
    class BadOrder(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.in_ = sr.Input(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[5:4]

    _check_error(BadOrder(), r"Upper bound must be greater than lower bound")


def test_FunctionParser_Subscript_part_select_errors():
    # Less tuple elements
    class LessTupleElems(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[(4,)]

    _check_error(LessTupleElems(), r"Indexed part-select requires a tuple")

    # More tuple elements
    class MoreTupleElems(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[4, 4, 1, True]

    _check_error(MoreTupleElems(), r"Indexed part-select requires a tuple")

    # Direction
    #
    # Integer direction
    class IntDir(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[4, 4, 1]

    _check_error(IntDir(), r"direction must be a Bits1 .*DESC")

    # Bits8 direction
    class Bits8Dir(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[4, 4, b8(1)]

    _check_error(Bits8Dir(), r"direction must be a Bits1 .*DESC")

    # Bits expression direction
    class BitsExprDir(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)
            s.out @= s.in_[4, 4, TRUE | TRUE]  # valid in assembling

    _check_error(BitsExprDir(), r"direction must be a Bits1 .*DESC")

    # Negative Bits width with DESC
    class NegBitsWidthDesc(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[4, -b8(4), DESC]

    _check_error(NegBitsWidthDesc(), r"integer width or explicit DESC")

    # Negative Bits expression width with DESC
    class NegBitsExprWidthDesc(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[4, -(b8(4) - b8(8)), DESC]

    _check_error(NegBitsExprWidthDesc(), r"integer width or explicit DESC")

    # LHS part-select of a parameterized width value
    class PartSelParamedLHS(sr.RawModule):
        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.out = sr.Output(s.WIDTH)

        @sr.comb
        def update(s):
            s.out /= 0
            s.out[0, 4] /= 1

    _check_error(PartSelParamedLHS(), r"Cannot assign .* parameterized width")

    # Negative integer width with DESC
    class NegIntWidthDesc(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[4, -4, DESC]

    _check_error(NegIntWidthDesc(), r"Descending .* width must be a positive")

    # Negative integer expression width with DESC
    class NegIntExprWidthDesc(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[4, 4 - 8, DESC]

    _check_error(NegIntExprWidthDesc(), r"width must be a positive")

    # Start index
    #
    # Integer is out of range
    class BadIntStart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[8, -4]

    _check_error(BadIntStart(), r"Start index 8 is out of range \[0, 7\]")

    # Integer expression is out of range
    class BadIntExprStart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[7 + 1, -4]

    _check_error(BadIntExprStart(), r"Start index 8 is out of range \[0, 7\]")

    # Bits constant index is out of range
    class BadBitsStart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b8(8), 4]

    _check_error(BadBitsStart(), r"Start index 8 is out of range \[0, 7\]")

    # Variable index width too wide for 2^n target
    class BadVarStart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.idx = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[s.idx, 4]

    _check_error(BadVarStart(), r"Start index .* too wide for range \[0, 7\]")

    # Variable expression index width too wide for non-2^n target
    class BadVarExprStart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(5)  # 5-bit target (non-2^n, threshold=10)
            s.idx1 = sr.Input(2)
            s.idx2 = sr.Input(2)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[cat(s.idx1, s.idx2), -4]

    _check_error(BadVarExprStart(), r"index .* too wide for range \[0, 4\]")

    # Width
    #
    # Variable width
    class VarWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.width = sr.Input(3)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[0, s.width]

    _check_error(VarWidth(), r"Part-select width must be a constant")

    # Variable expression as width
    class VarExprWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.width = sr.Input(3)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[2, s.width - 3, DESC]

    _check_error(VarExprWidth(), r"Part-select width must be a constant")

    # Lower bound is out of range, int width
    class BadIntLower(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[2, -4]

    _check_error(BadIntLower(), r"Part-select \[2 -: 4\] lower bound -1")

    # Lower bound is out of range, bits width
    class BadBitsLower(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[2, b3(4), DESC]

    _check_error(BadBitsLower(), r"Part-select \[2 -: 4\] lower bound -1")

    # Upper bound is out of range, int expression width
    class BadIntExprUpper(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[6, 2 + 1]

    _check_error(BadIntExprUpper(), r"Part-select \[6 \+: 3\] upper bound 8")

    # Upper bound is out of range, bits expression width
    class BadBitsExprUpper(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[6, b3(2) + b3(1)]

    _check_error(BadBitsExprUpper(), r"Part-select \[6 \+: 3\] upper bound 8")


def test_FunctionParser_Subscript_index_errors():
    # LHS bit-select of a parameterized width value
    class IndexParamedLHS(sr.RawModule):
        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.out = sr.Output(s.WIDTH)

        @sr.comb
        def update(s):
            s.out /= 0
            s.out[4] /= 1

    _check_error(IndexParamedLHS(), r"Cannot assign .* parameterized width")

    # Integer index is out of range
    class BadInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[8]

    _check_error(BadInt(), r"Index 8 is out of range \[0, 7\]")

    # Integer expression index is out of range
    class LargeIntExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[7 + 1]

    _check_error(LargeIntExpr(), r"Index 8 is out of range \[0, 7\]")

    class SmallIntExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[7 - 8]

    _check_error(SmallIntExpr(), r"Index -1 is out of range \[0, 7\]")

    # Bits constant index is out of range
    class BadBits(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b8(8)]

    _check_error(BadBits(), r"Index 8 is out of range \[0, 7\]")

    # Bits constant expression index is out of range
    class BadBitsExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b4(3) + b4(2)]

    _check_error(BadBitsExpr(), r"Index 5 is out of range \[0, 3\]")

    # Variable index width too wide for 2^n target
    class BadVar(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.idx = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[s.idx]

    _check_error(BadVar(), r"Index width 4 is too wide for range \[0, 7\]")

    # Variable expression index width too wide for non-2^n target
    class BadVarExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(5)  # 5-bit target (non-2^n, threshold=10)
            s.idx1 = sr.Input(2)
            s.idx2 = sr.Input(2)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[cat(s.idx1, s.idx2)]

    _check_error(BadVarExpr(), r"Index width 4 is too wide for range \[0, 4\]")


# Test constant expression evaluation
def test_FunctionParser_Subscript_index_const_expr_errors():
    # ast.Name
    class ExprTRUE(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[TRUE**8]

    _check_error(ExprTRUE(), r"Index 255 is out of range \[0, 7\]")

    # ast.Attribute
    class ExprReduce(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[(b8(0x0F) | b8(0xF0)).AO ** 4]

    _check_error(ExprReduce(), r"Index 15 is out of range \[0, 7\]")

    # ast.UnaryOp
    #
    class ExprInvert(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[~b8(7)]

    _check_error(ExprInvert(), r"Index 248 is out of range \[0, 7\]")

    class ExprNot(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b8(1) + (not b8(1))]

    _check_error(ExprNot(), r"Width mismatch: Bits8 \+ Bits1")

    class ExprUSub(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[-b8(1)]

    _check_error(ExprUSub(), r"Index 255 is out of range \[0, 7\]")

    # ast.BinOp
    #
    class ExprBitOp(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b8(8) | b8(3) & (b8(2) ^ b8(1))]

    _check_error(ExprBitOp(), r"Index 11 is out of range \[0, 7\]")

    class ExprArithOp(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b8(8) + b8(3) - (+b8(2) + b8(1))]

    _check_error(ExprArithOp(), r"Index 8 is out of range \[0, 7\]")

    class ExprPow(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b4(1) ** 2]

    _check_error(ExprPow(), r"Index 17 is out of range \[0, 7\]")

    class ExprShift(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b4(1) << (b8(2) + 1)]

    _check_error(ExprShift(), r"Index 8 is out of range \[0, 7\]")

    # ast.BoolOp
    class ExprBoolOp(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[Bool(b8(1) and b8(2) and b8(3) or b8(4)) ** 8]

    _check_error(ExprBoolOp(), r"Index 255 is out of range \[0, 7\]")

    # ast.IfExp
    class ExprCond(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b8(8) + 2 if 5 > 3 else b8(2)]

    _check_error(ExprCond(), r"Index 10 is out of range \[0, 7\]")

    # ast.Compare
    class ExprCompare(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[
                (b8(1) != b8(2)) ** 4 << (b4(0xA) > (b4(5) + b4(4)))
            ]

    _check_error(ExprCompare(), r"Index 14 is out of range \[0, 7\]")

    # ast.Call
    #
    class ExprZExt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b4(10).ext(8)]

    _check_error(ExprZExt(), r"Index 10 is out of range \[0, 7\]")

    class ExprSExt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[b2(3).S.ext(4)]

    _check_error(ExprSExt(), r"Index 15 is out of range \[0, 7\]")

    class ExprCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[cat(b2(1), b2(3), b2(3))]

    _check_error(ExprCat(), r"Index 31 is out of range \[0, 7\]")

    class ExprRep(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_[rep(2, b2(0), b2(1))]

    _check_error(ExprRep(), r"Index 17 is out of range \[0, 7\]")


def test_FunctionParser_UnaryOp_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, ~s.out)[:] /= s.in_**4

    _check_error(LHSCat(), r"Cannot assign to a unary expression")

    # Enum operand
    class EnumUnary(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= ~s.enum

    _check_error(EnumUnary(), r"Enum value cannot be used in a unary")

    # Integer is too large, checked in assignment
    class LargeInt_inAssign(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= ~256

    _check_error(LargeInt_inAssign(), r"is too wide for 8 bits")

    # Integer is too small, checked in assignment
    class SmallInt_inAssign(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= -129

    _check_error(SmallInt_inAssign(), r"is too wide for 8 bits")

    # Integer expression is too large, checked in BinOp
    class LargeInt_atBinRight(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):
            s.out /= s.in_ ^ ~(255 + 1)

    _check_error(LargeInt_atBinRight(), r"is too wide for 8 bits")

    # Integer expression is too small, checked in BinOp
    class SmallInt_atBinLeft(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= -((-255) - 1) & s.in_

    _check_error(SmallInt_atBinLeft(), r"is too wide for 8 bits")


def test_FunctionParser_BinOp_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, b8(0) | b8(1))[:] /= s.in_**4

    _check_error(LHSCat(), r"Cannot assign to a binary expression")

    # Unsupported binary operator
    class BadBinOp(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 @ s.in1

    _check_error(BadBinOp(), r"Operator '@' is not supported")

    # Integer is too large, width inferred from left
    class LargeIntRight(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 | 256

    _check_error(LargeIntRight(), r"is too wide for 8 bits")

    # Integer is too small, width inferred from right
    class SmallIntLeft(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= -129 ^ s.in1

    _check_error(SmallIntLeft(), r"is too wide for 8 bits")

    # Integer expression is too large
    class LargeIntExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 | ((256 & -1) + 1)

    _check_error(LargeIntExpr(), r"is too wide for 8 bits")

    # Integer expression is too small, checked in assignment
    class SmallInt_inAssign(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= -1 + -128

    _check_error(SmallInt_inAssign(), r"is too wide for 8 bits")

    # Integer is too large, checked in assignment
    class LargeInt_inAssign(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (255 & -1) + 1

    _check_error(LargeInt_inAssign(), r"is too wide for 8 bits")

    # Width mismatch
    class WidthMismatch(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 & s.in2

    _check_error(WidthMismatch(), r"Width mismatch: Bits8 & Bits4")


def test_FunctionParser_BinOp_param_width_errors():
    # A parameterized-width operand and a fixed-width operand
    class ParamedAndFixed(sr.RawModule):
        WIDTH = sr.ModuleParam(8)
        VALUE = sr.ModuleParam(Bits(WIDTH))

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output(8)
            s.out @= s.in1 & s.VALUE

    _check_error(ParamedAndFixed(VALUE=b8(0)), r"Parameterized width mismatch")

    # A Bits constant and a parameterized-width operand
    class BitsAndParamed(sr.RawModule):
        WIDTH = sr.ModuleParam(8)
        VALUE = sr.ModuleParam(Bits(WIDTH))

        @sr.build
        def build_all(s):
            s.out = sr.Output(8)
            s.out @= b8(0xFF) & s.VALUE

    _check_error(BitsAndParamed(VALUE=b8(0)), r"Parameterized width mismatch")

    # Two parameterized-width operands with different parameters
    class DiffParamed(sr.RawModule):
        WIDTH1 = sr.ModuleParam(8)
        WIDTH2 = sr.ModuleParam(8)
        VALUE1 = sr.ModuleParam(Bits(WIDTH1))
        VALUE2 = sr.ModuleParam(Bits(WIDTH2))

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(s.WIDTH1)
            s.out = sr.Output(s.WIDTH1)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 & s.VALUE1 & s.VALUE2

    _check_error(
        DiffParamed(VALUE1=b8(0), VALUE2=b8(0)),
        r"Parameterized width mismatch",
    )


def test_FunctionParser_BinOp_enum_errors():
    # Left enum operand
    class LeftEnum(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum & b8(0xFF)

    _check_error(LeftEnum(), r"Enum value cannot be used in a binary")

    # Right enum operand
    class RightEnum(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 1 + s.enum

    _check_error(RightEnum(), r"Enum value cannot be used in a binary")

    # Both enum operands
    class BothEnum(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum1 = s.Enum()
            s.enum2 = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum1 ^ s.enum2

    _check_error(BothEnum(), r"Enum value cannot be used in a binary")


def test_FunctionParser_BinOp_pow_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, b8(0) ** 1)[:] /= s.in_**4

    _check_error(LHSCat(), r"Cannot assign to a binary expression")

    # Replication (**) with integer as a part
    class RepIntPart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 0xF**4

    _check_error(RepIntPart(), r"Cannot replicate an integer constant")

    # Replication (**) with parameterized width part
    class RepParamWidth(sr.RawModule):
        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(s.WIDTH)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_**2

    _check_error(RepParamWidth(), r"Cannot replicate .* parameterized width")

    # Replication (**) with enum as a part
    class RepEnumPart(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.out = sr.Output(4)
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum**4

    _check_error(RepEnumPart(), r"Cannot replicate an enum value")

    # Replication (**) count parameter as Bits
    class RepBitsCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ ** b8(2)

    _check_error(RepBitsCount(), r"Replication count must be an integer")

    # Replication (**) count parameter as variable
    class RepVarCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.count = sr.Input(8)
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_**s.count

    _check_error(RepVarCount(), r"Replication count must be an integer")

    # Replication (**) count parameter as expression with variable
    class RepExprCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.count = sr.Input(8)
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ ** (s.count + 1)

    _check_error(RepExprCount(), r"Replication count must be an integer")

    # Replication (**) count parameter as constant expression
    class RepConstExprCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ ** (b8(2) + 4)

    _check_error(RepConstExprCount(), r"Replication count must be an integer")

    # Replication (**) with negative count
    class RepNegCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_**-1

    _check_error(RepNegCount(), r"Replication count must be non-negative")

    # Replication (**) with negative count expression
    class RepNegCountExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ ** (4 - 5)

    _check_error(RepNegCountExpr(), r"Replication count must be non-negative")


def test_FunctionParser_BinOp_shift_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, b8(0) << 4)[:] /= s.in_**4

    _check_error(LHSCat(), r"Cannot assign to a binary expression")

    # Folding integer shift
    class FoldIntShift(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (4 + 6) << (4 + 1)  # 0xA << 5

    _check_error(FoldIntShift(), r"is too wide for 8 bits")

    # Non-integer amount for an integer
    class IntShiftBits(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 1 << b8(4)

    _check_error(IntShiftBits(), r"supports only integer .* amount")

    # Signed left shift
    class SignedLeftShift(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.S << 2

    _check_error(SignedLeftShift(), r"Signed value supports only right shift")

    # Enum shift
    class EnumShift(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1
            C = 2

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum << 1

    _check_error(EnumShift(), r"Enum value cannot be used in a shift")


def test_FunctionParser_BinOp_shift_amount_errors():
    # Integer amount equals to width
    class BadInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ << 8

    _check_error(BadInt(), r"Shift amount 8 is out of range \[0, 7\]")

    # Integer amount is out of range
    class LargeInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ >> 10

    _check_error(LargeInt(), r"Shift amount 10 is out of range \[0, 7\]")

    # Integer expression amount out of range
    class LargeIntExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ << (7 + 1)

    _check_error(LargeIntExpr(), r"Shift amount 8 is out of range \[0, 7\]")

    class SmallIntExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ >> (3 - 5)

    _check_error(SmallIntExpr(), r"Shift amount -2 is out of range \[0, 7\]")

    # Bits constant amount out of range
    class BadBits(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ << b4(8)

    _check_error(BadBits(), r"Shift amount 8 is out of range \[0, 7\]")

    # Bits constant expression shift amount out of range
    class BadBitsExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ >> (b4(3) + b4(2))

    _check_error(BadBitsExpr(), r"Shift amount 5 is out of range \[0, 3\]")

    # Variable amount width too wide for 2^n value width
    class BadVar(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.shamt = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ << s.shamt

    _check_error(BadVar(), r"Shift amount width .* wide for range \[0, 7\]")

    # Variable expression amount width too wide for non-2^n value width
    class BadVarExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(5)  # 5-bit width (non-2^n, threshold=10)
            s.amt1 = sr.Input(2)
            s.amt2 = sr.Input(2)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ >> cat(s.amt1, s.amt2)

    _check_error(BadVarExpr(), r"width 4 is too wide for range \[0, 4\]")

    # Enum amount
    class EnumAmount(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_ << s.enum

    _check_error(EnumAmount(), r"Enum value cannot be used as shift amount")


def test_FunctionParser_BinOp_shift_param_width_errors():
    # A parameterized-width value and a fixed-width amount
    class ParamedShiftFixed(sr.RawModule):
        WIDTH = sr.ModuleParam(8)
        VALUE = sr.ModuleParam(Bits(WIDTH))

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Logic(s.WIDTH)
            s.out @= s.VALUE << s.in1

    _check_error(
        ParamedShiftFixed(VALUE=b8(1)), r"Parameterized width mismatch"
    )

    # A parameterized-width value and a amount with a different parameter
    class ParamedShiftDiff(sr.RawModule):
        WIDTH1 = sr.ModuleParam(8)
        WIDTH2 = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(s.WIDTH1)
            s.in2 = sr.Input(s.WIDTH2)
            s.out = sr.Logic(s.WIDTH1)
            s.out @= s.in2 << s.in1

    _check_error(ParamedShiftDiff(), r"Parameterized width mismatch")

    # A fixed-width value and a parameterized-width shift amount
    class FixedShiftParamed(sr.RawModule):
        WIDTH = sr.ModuleParam(3)
        AMT = sr.ModuleParam(Bits(WIDTH))

        @sr.build
        def build_all(s):
            s.out = sr.Logic(8)
            s.out @= b8(0x55) << s.AMT

    _check_error(FixedShiftParamed(AMT=b3(2)), r"Parameterized width mismatch")


def test_FunctionParser_BoolOp_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, b8(0) or b8(1))[:] /= s.in_**4

    _check_error(LHSCat(), r"Cannot assign to a boolean expression")

    # Enum operand.
    class EnumBoolOp(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum and b8(0xFF)

    _check_error(EnumBoolOp(), r"Enum value cannot be used in a boolean")

    # Boolean expression without Bool() wrapper
    class NoBoolBit(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(4)
            s.in2 = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 and s.in2

    _check_error(NoBoolBit(), r"Boolean 'and' requires Bool\(\)")

    # Wrap unary operation with Bool()
    class BoolUnaryOp(sr.RawModule):
        @sr.build
        def build_all(s):
            s.a = sr.Input(4)
            s.b = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Bool(~(s.a or s.b))

    _check_error(BoolUnaryOp(), r"Boolean 'or' requires Bool\(\)")

    # Wrap binary operation with Bool()
    class BoolBinOp(sr.RawModule):
        @sr.build
        def build_all(s):
            s.a = sr.Input(4)
            s.b = sr.Input(4)
            s.c = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Bool(s.a | (s.b and s.c))

    _check_error(BoolBinOp(), r"Boolean 'and' requires Bool\(\)")

    # Nested boolean expression separated by unary operation
    class NestedWithUnary(sr.RawModule):
        @sr.build
        def build_all(s):
            s.a = sr.Input(4)
            s.b = sr.Input(4)
            s.c = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Bool(s.a or ~(s.b and s.c))

    _check_error(NestedWithUnary(), r"Boolean 'and' requires Bool\(\)")

    # Nested boolean expression separated by binary operation
    class NestedWithBinOp(sr.RawModule):
        @sr.build
        def build_all(s):
            s.a = sr.Input(4)
            s.b = sr.Input(4)
            s.c = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Bool(s.a or (1 + (s.b and s.c)))

    _check_error(NestedWithBinOp(), r"Boolean 'and' requires Bool\(\)")

    # Mixed scalar value and vector in boolean operation
    class VecScalarV(sr.RawModule):
        @sr.build
        def build_all(s):
            s.scalar = sr.Input()
            s.vector = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.vector or s.scalar

    _check_error(VecScalarV(), r"Boolean 'or' requires Bool\(\)")

    # Mixed scalar value and Bits in boolean operation
    class BitsScalarV(sr.RawModule):
        @sr.build
        def build_all(s):
            s.scalar = sr.Input()
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= b8(1) and s.scalar

    _check_error(BitsScalarV(), r"Boolean 'and' requires Bool\(\)")

    # Scalar with integer in boolean operation
    class IntScalarV(sr.RawModule):
        @sr.build
        def build_all(s):
            s.scalar = sr.Input()
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 5 or s.scalar

    _check_error(IntScalarV(), r"Boolean 'or' requires Bool\(\)")


def test_FunctionParser_IfExp_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(7)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, s.in_[0] if s.in_ != 0 else FALSE)[:] /= s.in_**2

    _check_error(LHSCat(), r"Cannot assign to a conditional expression")

    # Var ? int : int
    class VarIntInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 42 if s.in_ > 100 else 24

    _check_error(VarIntInt(), r"Cannot infer width .* conditional expression")

    # Integer is too large, width inferred from left
    class LargeIntElse(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.sel = sr.Input()
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 if s.sel else 256

    _check_error(LargeIntElse(), r"is too wide for 8 bits")

    # Integer is too small, width inferred from right
    class SmallIntLeft(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.sel = sr.Input()
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= -129 if s.sel else s.in1

    _check_error(SmallIntLeft(), r"is too wide for 8 bits")

    # Integer expression is too large
    class LargeIntExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.sel = sr.Input()
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 if s.sel else (256 & -1) + 1

    _check_error(LargeIntExpr(), r"is too wide for 8 bits")

    # Width mismatch
    class WidthMismatch(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(4)
            s.sel = sr.Input()
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 if s.sel else s.in2

    _check_error(WidthMismatch(), r"Width mismatch: \<cond\> \? Bits8 : Bits4")


def test_FunctionParser_IfExp_enum_errors():
    # cond ? enum : int
    class ThenEnumElseInt(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1
            C = 2

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()
            s.sel = sr.Input()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum if s.sel else 0

    _check_error(ThenEnumElseInt(), r"Cannot convert integer constant to enum")

    # cond ? int : enum
    class ThenIntElseEnum(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1
            C = 2

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()
            s.sel = sr.Input()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 0 if s.sel else s.enum

    _check_error(ThenIntElseEnum(), r"Cannot convert integer constant to enum")

    # cond ? enum : Bits
    class EnumAndBits(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1
            C = 2

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()
            s.sel = sr.Input()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum if s.sel else b8(0xFF)

    _check_error(EnumAndBits(), r"Enum type mismatch in conditional expr")

    # cond ? enum1 : enum2
    class DiffEnums(sr.RawModule):
        class Enum1(sr.EnumBase):
            A = 0
            B = 1

        class Enum2(sr.EnumBase):
            X = 0
            Y = 1

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum1 = s.Enum1()
            s.enum2 = s.Enum2()
            s.sel = sr.Input()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum1 if s.sel else s.enum2

    _check_error(DiffEnums(), r"Enum type mismatch in conditional expression")


def test_FunctionParser_IfExp_param_width_errors():
    # A parameterized-width operand and a fixed-width operand
    class ParamedAndFixed(sr.RawModule):
        WIDTH = sr.ModuleParam(8)
        VALUE = sr.ModuleParam(Bits(WIDTH))

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output(8)
            s.out @= s.in1 if s.in1 else s.VALUE

    _check_error(ParamedAndFixed(VALUE=b8(0)), r"Parameterized width mismatch")

    # A Bits constant and a parameterized-width operand
    class BitsAndParamed(sr.RawModule):
        WIDTH = sr.ModuleParam(8)
        VALUE = sr.ModuleParam(Bits(WIDTH))

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(s.WIDTH)
            s.out = sr.Output(8)
            s.out @= b8(0xFF) if s.in1 else s.VALUE

    _check_error(BitsAndParamed(VALUE=b8(0)), r"Parameterized width mismatch")

    # Two parameterized-width operands with different parameters
    class DiffParamed(sr.RawModule):
        WIDTH1 = sr.ModuleParam(8)
        WIDTH2 = sr.ModuleParam(8)
        VALUE1 = sr.ModuleParam(Bits(WIDTH1))
        VALUE2 = sr.ModuleParam(Bits(WIDTH2))

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(s.WIDTH1)
            s.out = sr.Output(s.WIDTH1)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.VALUE1 if s.in1 else s.VALUE2

    _check_error(
        DiffParamed(VALUE1=b8(0), VALUE2=b8(0)),
        r"Parameterized width mismatch",
    )


def test_FunctionParser_Compare_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(7)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, s.in_ == b4(0))[:] /= s.in_**2

    _check_error(LHSCat(), r"Cannot assign to a comparison expression")

    # Chained comparison
    class ChainedComp(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.in3 = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 < s.in2 < s.in3

    _check_error(ChainedComp(), r"single comparison \(a OP b\) is supported")

    # Unsupported comparison operator
    class BadCompOp(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input()
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 is s.in1

    _check_error(BadCompOp(), r"Operator 'is' is not supported")

    # Signed comparison with unsigned right operand
    class BadSignedCompRight(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1.S < s.in2

    _check_error(BadSignedCompRight(), r"requires both operands to be signed")

    # Signed comparison with unsigned left operand
    class BadSignedCompLeft(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 < s.in2.S

    _check_error(BadSignedCompLeft(), r"requires both operands to be signed")

    # Integer is too large
    class LargeIntRight(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 == 256

    _check_error(LargeIntRight(), r"is too wide for 8 bits")

    # Integer is too small, width inferred from right
    class SmallIntLeft(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= -129 < s.in1

    _check_error(SmallIntLeft(), r"is too wide for 8 bits")

    # Integer expression is too large
    class LargeIntExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 != ((256 & -1) + 1)

    _check_error(LargeIntExpr(), r"is too wide for 8 bits")

    # Width mismatch
    class WidthMismatch(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in1 >= s.in2

    _check_error(WidthMismatch(), r"Width mismatch: Bits8 >= Bits4")


def test_FunctionParser_Compare_enum_errors():
    # Integer and enum
    class IntEnum(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1
            C = 2

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= 1 < s.enum

    _check_error(IntEnum(), r"Cannot convert integer constant to enum")

    # Enum and integer
    class EnumInt(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1
            C = 2

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum > 1

    _check_error(EnumInt(), r"Cannot convert integer constant to enum")

    # Enum and Bits
    class EnumBits(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1
            C = 2

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum != b8(0xFF)

    _check_error(EnumBits(), r"Enum type mismatch in comparison")

    # Different enums
    class DiffEnums(sr.RawModule):
        class Enum1(sr.EnumBase):
            A = 0
            B = 1

        class Enum2(sr.EnumBase):
            X = 0
            Y = 1

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum1 = s.Enum1()
            s.enum2 = s.Enum2()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum1 == s.enum2

    _check_error(DiffEnums(), r"Enum type mismatch in comparison")

    # Bad operator
    class BadOp(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.enum1 = s.Enum()
            s.enum2 = s.Enum()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.enum1 > s.enum2

    _check_error(BadOp(), r"Only '==' and '!=' comparisons are supported")


def test_FunctionParser_Compare_param_width_errors():
    # A parameterized-width operand and a fixed-width operand
    class ParamedAndFixed(sr.RawModule):
        WIDTH = sr.ModuleParam(8)
        VALUE = sr.ModuleParam(Bits(WIDTH))

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.out = sr.Output()
            s.out @= s.in1 > s.VALUE

    _check_error(ParamedAndFixed(VALUE=b8(0)), r"Parameterized width mismatch")

    # A Bits constant and a parameterized-width operand
    class BitsAndParamed(sr.RawModule):
        WIDTH = sr.ModuleParam(8)
        VALUE = sr.ModuleParam(Bits(WIDTH))

        @sr.build
        def build_all(s):
            s.out = sr.Output()
            s.out @= b8(0xFF) != s.VALUE

    _check_error(BitsAndParamed(VALUE=b8(0)), r"Parameterized width mismatch")

    # Two parameterized-width operands with different parameters
    class DiffParamed(sr.RawModule):
        WIDTH1 = sr.ModuleParam(8)
        WIDTH2 = sr.ModuleParam(8)
        VALUE1 = sr.ModuleParam(Bits(WIDTH1))
        VALUE2 = sr.ModuleParam(Bits(WIDTH2))

        @sr.build
        def build_all(s):
            s.in1 = sr.Input(s.WIDTH1)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.VALUE1 <= s.VALUE2

    _check_error(
        DiffParamed(VALUE1=b8(0), VALUE2=b8(0)),
        r"Parameterized width mismatch",
    )


def test_FunctionParser_Call_bits_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, b8(0))[:] /= s.in_**4

    _check_error(LHSCat(), r"Cannot assign to a Bits constant")

    # Bits constant, not b8()
    class BitsConst(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            Bits(8, 0)

    _check_error(BitsConst(), r"Use b<N>\(\) for Bits constants")

    # b<N> constant without argument
    class bConstNoArg(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            b8()

    _check_error(bConstNoArg(), r"b8\(\) requires exactly one argument")

    # b<N> constant with more arguments
    class bConstMoreArgs(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            b8(1, 2)

    _check_error(bConstMoreArgs(), r"b8\(\) requires exactly one argument")

    # b<N> constant with wrong argument
    class bConstWrongArg(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= b8(s.in_ + 1)

    _check_error(bConstWrongArg(), r"b8\(\) argument must be an integer")

    # Integer is too large
    class LargeInt(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            b8(256)

    _check_error(LargeInt(), r"is too wide for 8 bits")

    # Integer expression is too small
    class SmallIntExpr(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            b8(-128 - 1)

    _check_error(SmallIntExpr(), r"is too wide for 8 bits")


def test_FunctionParser_Call_bits_ext_errors():
    # No arguments
    class ExtNoArg(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.ext()

    _check_error(ExtNoArg(), r"ext\(\) requires exactly one argument, got 0")

    # More arguments
    class ExtMoreArgs(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.ext(16, 32)

    _check_error(ExtMoreArgs(), r"requires exactly one argument, got 2")

    # Variable width argument
    class ExtVarWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.width = sr.Input(4)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.ext(s.width)

    _check_error(ExtVarWidth(), r"argument must be an integer constant")

    # Parameterized width
    class ExtParamWidth(sr.RawModule):
        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(s.WIDTH)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.ext(16)

    _check_error(ExtParamWidth(), r"Cannot extend .* parameterized width.")

    # Bits width argument
    class ExtBitsWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= s.in_.ext(b8(16))

    _check_error(ExtBitsWidth(), r"argument must be an integer constant")

    # Small width argument
    class ExtSmallWidth(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(4)
            s.in2 = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= (s.in1 + s.in2).ext(4)

    _check_error(ExtSmallWidth(), r"must be greater than the current width 4")


def test_FunctionParser_Call_Bool_errors():
    # In LHS cat()
    class LHSCat(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            cat(s.out, Bool(1))[:] /= s.in_**4

    _check_error(LHSCat(), r"Cannot assign to a Bool\(\) expression")

    # More arguments for Bool()
    class BoolMoreArgs(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(4)
            s.in2 = sr.Input(4)
            s.out = sr.Output()

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= Bool(s.in1, s.in2)

    _check_error(BoolMoreArgs(), r"Bool\(\) .* one argument, got 2")

    # Enum argument for Bool()
    class BoolEnumArg(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1
            C = 2

        @sr.build
        def build_all(s):
            s.in_ = s.Enum().input()
            s.out = sr.Output()
            s.out @= Bool(s.in_)

    _check_error(BoolEnumArg(), r"Enum value cannot be converted to a boolean")


def test_FunctionParser_Call_cat_errors():
    # Less arguments for cat()
    class CatLessArgs(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= cat(s.in_)

    _check_error(CatLessArgs(), r"cat\(\) requires .* two arguments, got 1")

    # cat() with integer argument
    class CatInt(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= cat(s.in_, 0xF)

    _check_error(CatInt(), r"Cannot concatenate an integer constant")

    # cat() with integer expression argument
    class CatIntExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= cat(s.in_, 0xA | 0xF)

    _check_error(CatIntExpr(), r"Cannot concatenate an integer constant")

    # Parameterized width argument
    class CatParamWidth(sr.RawModule):
        WIDTH = sr.ModuleParam(4)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(s.WIDTH)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= cat(s.in_, b4(0xF))

    _check_error(CatParamWidth(), r"Cannot concatenate .* parameterized width")

    # Enum argument
    class CatEnum(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.in_ = s.Enum().input()
            s.out = sr.Output(5)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= cat(s.in_, b4(0xF))

    _check_error(CatEnum(), r"Cannot concatenate an enum value")


def test_FunctionParser_Call_rep_errors():
    # rep() at LHS
    class RepLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):
            rep(2, s.out)[:] /= s.in_

    _check_error(RepLHS(), r"Cannot assign to a rep\(\)")

    # Less arguments for rep()
    class RepLessArgs(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(2)

    _check_error(RepLessArgs(), r"rep\(\) requires .* two arguments, got 1")

    # rep() count parameter as Bits
    class RepBitsCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(b8(2), s.in_)

    _check_error(RepBitsCount(), r"rep\(\) count argument must be an integer")

    # rep() count parameter as variable
    class RepVarCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.count = sr.Input(8)
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(s.count, s.in_)

    _check_error(RepVarCount(), r"rep\(\) count argument must be an integer")

    # rep() count parameter as expression with variable
    class RepExprCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.count = sr.Input(8)
            s.in_ = sr.Input(4)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(s.count + 1, s.in_)

    _check_error(RepExprCount(), r"rep\(\) count argument must be an integer")

    # rep() count parameter as constant expression
    class RepConstExprCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(b8(2) + 4, s.in_)

    _check_error(RepConstExprCount(), r"rep\(\) count argument .* integer")

    # rep() with negative count
    class RepNegIntCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(-1, s.in_)

    _check_error(RepNegIntCount(), r"count argument must be non-negative")

    # rep() with negative integer expression count
    class RepNegIntExprCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(1 - 2, s.in_)

    _check_error(RepNegIntExprCount(), r"count argument must be non-negative")

    # rep() with integer as a part
    class RepIntPart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(2, s.in_, 0xF)

    _check_error(RepIntPart(), r"Cannot replicate an integer constant")

    # rep() with integer expression as a part
    class RepIntExprPart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(4)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(2, s.in_, 0xA | 0xF)

    _check_error(RepIntExprPart(), r"Cannot replicate an integer constant")

    # Parameterized width part
    class RepParamWidth(sr.RawModule):
        WIDTH = sr.ModuleParam(4)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(s.WIDTH)
            s.out = sr.Output(16)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(2, s.in_, b4(0xF))

    _check_error(RepParamWidth(), r"Cannot replicate .* parameterized width")

    # Enum part
    class RepEnumPart(sr.RawModule):
        class Enum(sr.EnumBase):
            A = 0
            B = 1

        @sr.build
        def build_all(s):
            s.in_ = s.Enum().input()
            s.out = sr.Output(10)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= rep(2, s.in_, b4(0xF))

    _check_error(RepEnumPart(), r"Cannot replicate an enum value")


def test_FunctionParser_Call_range_errors():
    # At LHS
    class RangeLHS(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):
            range(0, 10)[:] /= s.in_

    _check_error(RangeLHS(), r"range\(\) can only be used in a for loop")

    # Range only
    class RangeOnly(sr.RawModule):
        @sr.comb
        def update(s):  # pragma: no cover
            range(10)

    _check_error(RangeOnly(), r"range\(\) can only be used in a for loop")

    # Assign range
    class AssignRange(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= range(0, 10)

    _check_error(AssignRange(), r"range\(\) can only be used in a for loop")

    # Range in expression
    class RangeInExpr(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(4)

        @sr.comb
        def update(s):  # pragma: no cover
            s.out /= range(0, 10) + 1

    _check_error(RangeInExpr(), r"range\(\) can only be used in a for loop")

    # No argument
    class NoArg(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range():
                s.out /= i

    _check_error(NoArg(), r"requires 1 to 3 arguments, got 0")

    # More than 3 arguments
    class MoreArgs(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(0, 10, 1, 2):
                s.out /= i

    _check_error(MoreArgs(), r"requires 1 to 3 arguments, got 4")

    # Negative start
    class NegStart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(-1, 10):
                s.out /= i

    _check_error(NegStart(), r"lower bound must be non-negative")

    # Negative count
    class NegCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(-1):
                s.out /= i

    _check_error(NegCount(), r"count must be positive")

    # Zero count
    class ZeroCount(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(0):
                s.out /= i

    _check_error(ZeroCount(), r"count must be positive")

    # Zero stop
    class ZeroStop(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(0, 0):
                s.out /= i

    _check_error(ZeroStop(), r"upper bound must be greater than lower bound")

    # stop < start
    class SmallStop(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(10, 9):
                s.out /= i

    _check_error(SmallStop(), r"upper bound must be greater than lower bound")

    # stop == start
    class SameStop(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(10, 10):
                s.out /= i

    _check_error(SameStop(), r"upper bound must be greater than lower bound")

    # Negative step
    class NegStep(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(0, 10, -1):
                s.out /= i

    _check_error(NegStep(), r"step must be positive")

    # Zero step
    class ZeroStep(sr.RawModule):
        @sr.build
        def build_all(s):
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(0, 10, 0):
                s.out /= i

    _check_error(ZeroStep(), r"step must be positive")


def test_FunctionParser_Call_range_arg_errors():
    # Variable start
    class VarStart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(s.in_, 10):
                s.out /= i

    _check_error(VarStart(), r"lower bound must be an integer")

    # Bits start
    class BitsStart(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(b8(0), 10):
                s.out /= i

    _check_error(BitsStart(), r"lower bound must be an integer")

    # Variable stop
    class VarStop(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(0, s.in_):
                s.out /= i

    _check_error(VarStop(), r"upper bound must be an integer")

    # Bits stop
    class BitsStop(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(0, b8(10)):
                s.out /= i

    _check_error(BitsStop(), r"upper bound must be an integer")

    # Variable step
    class VarStep(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(0, 10, s.in_):
                s.out /= i

    _check_error(VarStep(), r"step must be an integer")

    # Bits step
    class BitsStep(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)

        @sr.comb
        def update(s):  # pragma: no cover
            for i in range(0, 10, b8(1)):
                s.out /= i

    _check_error(BitsStep(), r"step must be an integer")


# Print all error messages by replacing _check_error
#
def _print_parsing_error(top: sr.RawModule, error: str):
    tree = sr.SRStage()(top)
    tree_ir = StructurePass()(tree)
    try:
        BehaviorPass()(tree_ir)
    except SRSyntaxError as e:
        print(e)


def print_FunctionParser_errors():
    global _check_error
    orig_check_error = _check_error
    _check_error = _print_parsing_error
    test_FunctionParser_driving_errors()
    test_FunctionParser_port_connection_errors()
    test_FunctionParser_connection_errors()
    test_FunctionParser_comb_block_errors()
    test_FunctionParser_seq_block_errors()
    test_FunctionParser_seq_block_edge_errors()
    test_FunctionParser_nested_errors()
    test_FunctionParser_Assign_errors()
    test_FunctionParser_AugAssign_op_errors()
    test_FunctionParser_AugAssign_type_errors()
    test_FunctionParser_AugAssign_width_errors()
    test_FunctionParser_AugAssign_drive_errors()
    test_FunctionParser_Match_errors()
    test_FunctionParser_Match_enum_errors()
    test_FunctionParser_Match_bit_pattern_errors()
    test_FunctionParser_Match_bit_complete_errors()
    test_FunctionParser_For_errors()
    test_FunctionParser_For_i32_var_errors()
    test_FunctionParser_Constant_errors()
    test_FunctionParser_Name_errors()
    test_FunctionParser_Name_global_errors()
    test_FunctionParser_Name_global_i32_errors()
    test_FunctionParser_Attribute_errors()
    test_FunctionParser_Attribute_submodule_errors()
    test_FunctionParser_Attribute_bits_property_errors()
    test_FunctionParser_Attribute_array_errors()
    test_FunctionParser_Subscript_errors()
    test_FunctionParser_Subscript_array_errors()
    test_FunctionParser_Subscript_indexable_errors()
    test_FunctionParser_Subscript_slice_errors()
    test_FunctionParser_Subscript_part_select_errors()
    test_FunctionParser_Subscript_index_errors()
    test_FunctionParser_Subscript_index_const_expr_errors()
    test_FunctionParser_UnaryOp_errors()
    test_FunctionParser_BinOp_errors()
    test_FunctionParser_BinOp_param_width_errors()
    test_FunctionParser_BinOp_enum_errors()
    test_FunctionParser_BinOp_pow_errors()
    test_FunctionParser_BinOp_shift_errors()
    test_FunctionParser_BinOp_shift_amount_errors()
    test_FunctionParser_BinOp_shift_param_width_errors()
    test_FunctionParser_BoolOp_errors()
    test_FunctionParser_IfExp_errors()
    test_FunctionParser_IfExp_enum_errors()
    test_FunctionParser_IfExp_param_width_errors()
    test_FunctionParser_Compare_errors()
    test_FunctionParser_Compare_enum_errors()
    test_FunctionParser_Compare_param_width_errors()
    test_FunctionParser_Call_bits_errors()
    test_FunctionParser_Call_bits_ext_errors()
    test_FunctionParser_Call_Bool_errors()
    test_FunctionParser_Call_cat_errors()
    test_FunctionParser_Call_rep_errors()
    test_FunctionParser_Call_range_errors()
    test_FunctionParser_Call_range_arg_errors()
    _check_error = orig_check_error
