# Tests for BehaviorPass
#

import comopy.spyre as sr
import comopy.testcases.ex_HDLBits_no_conn as ex
from comopy.ir.behavior_pass import BehaviorPass
from comopy.ir.circt_ir import ir_to_str, ir_type_name
from comopy.ir.structure_pass import StructurePass
from comopy.spyre import cat
from comopy.utils import match_lines


def test_BehaviorPass_call():
    mlir_module = (
        "module {\n"
        "  hw.module @Wire1(in %in_ : i1, out out : i1) {\n"
        '    sv.verbatim "// Variables for output ports"\n'
        "    %__out = sv.logic : !hw.inout<i1>\n"
        '    sv.verbatim ""\n'
        '    sv.verbatim "// @comb update()"\n'
        "    sv.alwayscomb {\n"
        "      sv.bpassign %__out, %in_ : i1\n"
        "    }\n"
        '    sv.verbatim ""\n'
        "    %0 = sv.read_inout %__out : !hw.inout<i1>\n"
        "    hw.output %0 : i1\n"
        "  }\n"
        "}\n"
    )

    top = ex.Wire1()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    assert tree_s is tree
    assert ir_type_name(tree_s.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    tree_b = BehaviorPass()(tree_s)
    assert tree_b is tree_s
    assert ir_type_name(tree_b.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    bir_str = ir_to_str(tree_b.ir_top)
    assert match_lines(bir_str, mlir_module)


def test_BehaviorPass_no_outport():
    class Tester(sr.RawModule):
        @sr.build
        def no_ports(s):
            s.a = sr.Logic()
            s.b = sr.Logic()
            s.c = sr.Logic()

        @sr.comb
        def update(s):
            s.a /= 1
            s.b /= 0
            s.c /= s.a & s.b

    mlir_module = (
        "module {\n"
        "  hw.module @Tester() {\n"
        "    %a = sv.logic : !hw.inout<i1>\n"
        "    %b = sv.logic : !hw.inout<i1>\n"
        "    %c = sv.logic : !hw.inout<i1>\n"
        '    sv.verbatim ""\n'
        '    sv.verbatim "// @comb update()"\n'
        "    sv.alwayscomb {\n"
        "      %true = hw.constant true\n"
        "      sv.bpassign %a, %true : i1\n"
        "      %false = hw.constant false\n"
        "      sv.bpassign %b, %false : i1\n"
        "      %0 = sv.read_inout %a : !hw.inout<i1>\n"
        "      %1 = sv.read_inout %b : !hw.inout<i1>\n"
        "      %2 = comb.and %0, %1 : i1\n"
        "      sv.bpassign %c, %2 : i1\n"
        "    }\n"
        '    sv.verbatim ""\n'
        "    hw.output\n"
        "  }\n"
        "}\n"
    )

    top = Tester()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    tree_b = BehaviorPass()(tree_s)
    assert ir_type_name(tree_b.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    bir_str = ir_to_str(tree_b.ir_top)
    assert match_lines(bir_str, mlir_module)


def test_BehaviorPass_struct():
    class StructA(sr.PackedStruct):
        a = sr.Logic(8)
        b = sr.Logic(8)
        c = sr.Logic(4)

    class StructB(sr.PackedStruct):
        x = sr.Logic(8)
        y = sr.Logic(8)
        z = sr.Logic(4)

    class Top(sr.RawModule):
        @sr.build
        def ports(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output(8)

        @sr.build
        def structs(s):
            s.s1 = StructA()
            s.s2 = StructA()
            s.s3 = StructB()
            s.s1.a @= s.in1
            s.s1.b @= s.in2
            s.s1.c @= s.s1.a[:4] & s.s1.b[4:]
            s.s2.a @= s.s1.a
            s.s2.b @= s.s1.b
            s.s2.c @= s.s1.c
            s.s3 @= s.s1

        @sr.comb
        def result(s):  # pragma: no cover
            s.out /= cat(s.s2.c[:4], s.s2.b[:2], s.s2.a[:2])

    mlir_module = (
        "module {\n"
        "  hw.type_scope @global {\n"
        "    hw.typedecl @StructA : !hw.struct<a: i8, b: i8, c: i4>\n"
        "    hw.typedecl @StructB : !hw.struct<x: i8, y: i8, z: i4>\n"
        "  }\n"
        "  hw.module @Top(in %in1 : i8, in %in2 : i8, out out : i8) {\n"
        '    sv.verbatim "// Variables for output ports"\n'
        "    %__out = sv.logic : !hw.inout<i8>\n"
        '    sv.verbatim ""\n'
        "    %s1 = sv.reg : !hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>> \n"
        "    %s2 = sv.reg : !hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>> \n"
        "    %s3 = sv.reg : !hw.inout<typealias<@global::@StructB, "
        "!hw.struct<x: i8, y: i8, z: i4>>> \n"
        '    sv.verbatim ""\n'
        '    sv.verbatim "// @build structs()"\n'
        '    %0 = sv.struct_field_inout %s1["a"] : '
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        "    sv.assign %0, %in1 : i8\n"
        '    %1 = sv.struct_field_inout %s1["b"] : '
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        "    sv.assign %1, %in2 : i8\n"
        '    %2 = sv.struct_field_inout %s1["c"] : '
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        "    %3 = sv.read_inout %s1 : "
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        '    %a = hw.struct_extract %3["a"] : '
        "!hw.typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>\n"
        "    %4 = comb.extract %a from 0 : (i8) -> i4\n"
        "    %5 = sv.read_inout %s1 : "
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        '    %b = hw.struct_extract %5["b"] : '
        "!hw.typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>\n"
        "    %6 = comb.extract %b from 4 : (i8) -> i4\n"
        "    %7 = comb.and %4, %6 : i4\n"
        "    sv.assign %2, %7 : i4\n"
        '    %8 = sv.struct_field_inout %s2["a"] : '
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        "    %9 = sv.read_inout %s1 : "
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        '    %a_0 = hw.struct_extract %9["a"] : '
        "!hw.typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>\n"
        "    sv.assign %8, %a_0 : i8\n"
        '    %10 = sv.struct_field_inout %s2["b"] : '
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        "    %11 = sv.read_inout %s1 : "
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        '    %b_1 = hw.struct_extract %11["b"] : '
        "!hw.typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>\n"
        "    sv.assign %10, %b_1 : i8\n"
        '    %12 = sv.struct_field_inout %s2["c"] : '
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        "    %13 = sv.read_inout %s1 : "
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        '    %c = hw.struct_extract %13["c"] : '
        "!hw.typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>\n"
        "    sv.assign %12, %c : i4\n"
        "    %14 = sv.read_inout %s1 : "
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        "    %15 = hw.bitcast %14 : "
        "(!hw.typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>) -> "
        "!hw.typealias<@global::@StructB, "
        "!hw.struct<x: i8, y: i8, z: i4>>\n"
        "    sv.assign %s3, %15 : !hw.typealias<@global::@StructB, "
        "!hw.struct<x: i8, y: i8, z: i4>>\n"
        '    sv.verbatim ""\n'
        '    sv.verbatim "// @comb result()"\n'
        "    sv.alwayscomb {\n"
        "      %17 = sv.read_inout %s2 : "
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        '      %c_2 = hw.struct_extract %17["c"] : '
        "!hw.typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>\n"
        "      %18 = comb.extract %c_2 from 0 : (i4) -> i4\n"
        "      %19 = sv.read_inout %s2 : "
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        '      %b_3 = hw.struct_extract %19["b"] : '
        "!hw.typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>\n"
        "      %20 = comb.extract %b_3 from 0 : (i8) -> i2\n"
        "      %21 = sv.read_inout %s2 : "
        "!hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>>\n"
        '      %a_4 = hw.struct_extract %21["a"] : '
        "!hw.typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>\n"
        "      %22 = comb.extract %a_4 from 0 : (i8) -> i2\n"
        "      %23 = comb.concat %18, %20, %22 : i4, i2, i2\n"
        "      sv.bpassign %__out, %23 : i8\n"
        "    }\n"
        '    sv.verbatim ""\n'
        "    %16 = sv.read_inout %__out : !hw.inout<i8>\n"
        "    hw.output %16 : i8\n"
        "  }\n"
        "}\n"
    )

    top = Top()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    tree_b = BehaviorPass()(tree_s)
    assert tree_b is tree
    assert ir_type_name(tree_b.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    bir_str = ir_to_str(tree_b.ir_top)
    assert match_lines(bir_str, mlir_module)


def test_BehaviorPass_copy_from_template():
    class Inner(sr.RawModule):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.out @= ~s.in_

    class Sub(sr.Module):
        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.inner = Inner(s.in_)
            s.reg = sr.Logic(8)
            s.result = sr.Logic(8)
            s.out @= s.result

        @sr.seq
        def update_ff(s):
            s.reg <<= s.inner.out + 1

        @sr.comb
        def update(s):
            s.result /= s.reg + 2

    class Top(sr.Module):
        @sr.build
        def build_all(s):
            s.in1 = sr.Input(8)
            s.in2 = sr.Input(8)
            s.out = sr.Output(8)
            s.u1 = Sub(s.in1)
            s.u2 = Sub(s.in2)
            s.out @= s.u1.out + s.u2.out

    top = Top()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    tree_b = BehaviorPass()(tree_s)
    assert tree_b is tree_s
    assert ir_type_name(tree_b.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    assert ir_type_name(top.u1.ir) == "HWModuleOp"
    assert top.u2.ir is None

    node = top.u2.node
    assert len(node.inst_blocks) == 1
    assert not node.inst_blocks[0].edges.pos_edges
    assert not node.inst_blocks[0].edges.neg_edges
    assert node.inst_blocks[0].deps.reads == {"inner.in_"}
    assert node.inst_blocks[0].deps.writes == {"inner.out"}
    assert node.inst_blocks[0].id == "[inst]inner"
    assert len(node.conn_blocks) == 2
    assert not node.conn_blocks[0].edges.pos_edges
    assert not node.conn_blocks[0].edges.neg_edges
    assert node.conn_blocks[0].deps.reads == {"in_"}
    assert node.conn_blocks[0].deps.writes == {"inner.in_"}
    assert node.conn_blocks[0].id == "[conn]inner.in_"
    assert not node.conn_blocks[1].edges.pos_edges
    assert not node.conn_blocks[1].edges.neg_edges
    assert node.conn_blocks[1].deps.reads == {"result"}
    assert node.conn_blocks[1].deps.writes == {"out"}
    assert node.conn_blocks[1].id == "[conn]s.out"
    assert len(node.comb_blocks) == 1
    assert not node.comb_blocks[0].edges.pos_edges
    assert not node.comb_blocks[0].edges.neg_edges
    assert node.comb_blocks[0].deps.reads == {"reg"}
    assert node.comb_blocks[0].deps.writes == {"result"}
    assert node.comb_blocks[0].id == "[comb]update"
    assert len(node.seq_blocks) == 1
    assert node.seq_blocks[0].edges.pos_edges == ["clk"]
    assert not node.seq_blocks[0].edges.neg_edges
    assert node.seq_blocks[0].deps.reads == {"clk", "inner.out"}
    assert node.seq_blocks[0].deps.writes == {"reg"}
    assert node.seq_blocks[0].id == "[seq]update_ff"
