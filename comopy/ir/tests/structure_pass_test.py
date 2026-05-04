# Tests for StructurePass
#

import pytest

import comopy.spyre as sr
import comopy.testcases.ex_HDLBits_no_conn as ex
from comopy.ir.circt_ir import ir_to_str, ir_type_name
from comopy.ir.structure_pass import StructurePass
from comopy.spyre import cat
from comopy.utils import match_lines


def test_StructurePass_call():
    mlir_module = (
        "module {\n"
        "  hw.module @Wire1(in %in_ : i1, out out : i1) {\n"
        '    sv.verbatim "// Variables for output ports"\n'
        "    %__out = sv.logic : !hw.inout<i1>\n"
        '    sv.verbatim ""\n'
        '    sv.verbatim "// Local parameters"\n'
        '    sv.verbatim "// [MARKER] Local parameters"\n'
        '    sv.verbatim ""\n'
        "    %0 = sv.read_inout %__out : !hw.inout<i1>\n"
        "    hw.output %0 : i1\n"
        "  }\n"
        "}\n"
    )

    top = ex.Wire1(name="top")
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    assert tree_s is tree
    assert ir_type_name(tree_s.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    ir_str = ir_to_str(tree_s.ir_top)
    assert match_lines(ir_str, mlir_module)

    with pytest.raises(RuntimeError, match=r"IR has already .* Wire1\(top\)"):
        StructurePass()(tree_s)


def test_StructurePass_no_outport():
    class Tester(sr.RawModule):
        @sr.build
        def no_ports(s):
            s.a = sr.Logic()
            s.b = sr.Logic()
            s.c = sr.Logic()

        @sr.comb
        def update(s):
            s.c /= s.a & s.b

    mlir_module = (
        "module {\n"
        "  hw.module @Tester() {\n"
        '    sv.verbatim "// Local parameters"\n'
        '    sv.verbatim "// [MARKER] Local parameters"\n'
        "    %a = sv.logic : !hw.inout<i1>\n"
        "    %b = sv.logic : !hw.inout<i1>\n"
        "    %c = sv.logic : !hw.inout<i1>\n"
        '    sv.verbatim ""\n'
        "    hw.output\n"
        "  }\n"
        "}\n"
    )

    top = Tester()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    assert tree_s is tree
    assert ir_type_name(tree_s.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    ir_str = ir_to_str(tree_s.ir_top)
    assert match_lines(ir_str, mlir_module)


def test_StructurePass_submodule():
    class NoInOut(sr.RawModule):
        @sr.build
        def build_all(s):
            ...

    class Sub1(sr.RawModule):
        @sr.build
        def build_all(s):
            s.x = sr.Input()
            s.out = sr.Output()
            s.out @= s.x

    class Sub2(sr.RawModule):
        @sr.build
        def build_all(s):
            s.a = sr.Input()
            s.b = sr.Input()
            s.out = sr.Output()
            s.out @= s.a ^ s.b

    class Top(sr.RawModule):
        @sr.build
        def ports(s):
            s.in1 = sr.Input()
            s.in2 = sr.Input()
            s.in3 = sr.Input()
            s.in4 = sr.Input()
            s.out = sr.Output()
            s.res1 = sr.Logic()
            s.res2 = sr.Logic()
            s.res3 = sr.Logic()
            s.out @= s.res1 & s.res2 & s.res3

        @sr.build
        def build_no_inout_sub(s):
            s.no_inout = NoInOut()

        @sr.build
        def build_inout_sub(s):
            s.sub1 = Sub1(s.in1, s.res1)
            s.sub2 = Sub2(a=s.in2, b=s.in3, out=s.res2)
            s.sub3 = Sub1(s.in4, s.res3)

    mlir_top = (
        "  hw.module @Top(in %in1 : i1, in %in2 : i1, in %in3 : i1, "
        "in %in4 : i1, out out : i1) {\n"
        '    sv.verbatim "// Variables for output ports"\n'
        "    %__out = sv.logic : !hw.inout<i1>\n"
        '    sv.verbatim ""\n'
        '    sv.verbatim "// Local parameters"\n'
        '    sv.verbatim "// [MARKER] Local parameters"\n'
        "    %res1 = sv.logic : !hw.inout<i1>\n"
        "    %res2 = sv.logic : !hw.inout<i1>\n"
        "    %res3 = sv.logic : !hw.inout<i1>\n"
        '    sv.verbatim ""\n'
        '    sv.verbatim "// NoInOut no_inout"\n'
        '    sv.verbatim "// @patch-seg-begin '
        "{\\22id\\22:\\22_Unknown_::Sub_no_inout\\22,"
        '\\22reason\\22:\\22Submodule\\22}"\n'
        '    hw.instance "no_inout" @NoInOut() -> ()\n'
        '    sv.verbatim "// @patch-seg-end '
        "{\\22id\\22:\\22_Unknown_::Sub_no_inout\\22,"
        '\\22reason\\22:\\22Submodule\\22}"\n'
        '    sv.verbatim ""\n'
        '    sv.verbatim "// Sub1 sub1"\n'
        '    sv.verbatim "// @patch-seg-begin '
        "{\\22id\\22:\\22_Unknown_::Sub_sub1\\22,"
        '\\22reason\\22:\\22Submodule\\22}"\n'
        '    %sub1.out = hw.instance "sub1" @Sub1(x: %in1: i1) -> (out: i1)\n'
        "    sv.assign %res1, %sub1.out : i1\n"
        '    sv.verbatim "// @patch-seg-end '
        "{\\22id\\22:\\22_Unknown_::Sub_sub1\\22,"
        '\\22reason\\22:\\22Submodule\\22}"\n'
        '    sv.verbatim ""\n'
        '    sv.verbatim "// Sub2 sub2"\n'
        '    sv.verbatim "// @patch-seg-begin '
        "{\\22id\\22:\\22_Unknown_::Sub_sub2\\22,"
        '\\22reason\\22:\\22Submodule\\22}"\n'
        '    %sub2.out = hw.instance "sub2" @Sub2(a: %in2: i1, b: %in3: i1) '
        "-> (out: i1)\n"
        "    sv.assign %res2, %sub2.out : i1\n"
        '    sv.verbatim "// @patch-seg-end '
        "{\\22id\\22:\\22_Unknown_::Sub_sub2\\22,"
        '\\22reason\\22:\\22Submodule\\22}"\n'
        '    sv.verbatim ""\n'
        '    sv.verbatim "// Sub1 sub3"\n'
        '    sv.verbatim "// @patch-seg-begin '
        "{\\22id\\22:\\22_Unknown_::Sub_sub3\\22,"
        '\\22reason\\22:\\22Submodule\\22}"\n'
        '    %sub3.out = hw.instance "sub3" @Sub1(x: %in4: i1) -> (out: i1)\n'
        "    sv.assign %res3, %sub3.out : i1\n"
        '    sv.verbatim "// @patch-seg-end '
        "{\\22id\\22:\\22_Unknown_::Sub_sub3\\22,"
        '\\22reason\\22:\\22Submodule\\22}"\n'
        '    sv.verbatim ""\n'
        '    sv.verbatim ""\n'
        "    %0 = sv.read_inout %__out : !hw.inout<i1>\n"
        "    hw.output %0 : i1\n"
        "  }\n"
    )

    top = Top()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    assert tree_s is tree
    assert ir_type_name(tree_s.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    assert ir_type_name(top.no_inout.ir) == "HWModuleOp"
    assert ir_type_name(top.sub1.ir) == "HWModuleOp"
    assert ir_type_name(top.sub2.ir) == "HWModuleOp"
    assert top.sub3.ir is None
    ir_str = ir_to_str(tree_s.ir_top)
    assert match_lines(ir_str, mlir_top)


def test_StructurePass_struct():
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
        '    sv.verbatim "// Local parameters"\n'
        '    sv.verbatim "// [MARKER] Local parameters"\n'
        "    %s1 = sv.reg : !hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>> \n"
        "    %s2 = sv.reg : !hw.inout<typealias<@global::@StructA, "
        "!hw.struct<a: i8, b: i8, c: i4>>> \n"
        "    %s3 = sv.reg : !hw.inout<typealias<@global::@StructB, "
        "!hw.struct<x: i8, y: i8, z: i4>>> \n"
        '    sv.verbatim ""\n'
        "    %0 = sv.read_inout %__out : !hw.inout<i8>\n"
        "    hw.output %0 : i8\n"
        "  }\n"
        "}\n"
    )

    top = Top()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    assert tree_s is tree
    assert ir_type_name(tree_s.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    ir_str = ir_to_str(tree_s.ir_top)
    assert match_lines(ir_str, mlir_module)


def test_StructurePass_array():
    class Memory(sr.Module):
        @sr.build
        def build_all(s):
            s.addr = sr.Input(4)
            s.data = sr.Output(8)

            s.mem = sr.Logic(8) @ 16
            s.data @= s.mem[s.addr]

    mlir_module = (
        "module {\n"
        "  hw.module @Memory(in %clk : i1, in %addr : i4, out data : i8) {\n"
        '    sv.verbatim "// Variables for output ports"\n'
        "    %__data = sv.logic : !hw.inout<i8>\n"
        '    sv.verbatim ""\n'
        '    sv.verbatim "// Local parameters"\n'
        '    sv.verbatim "// [MARKER] Local parameters"\n'
        "    %mem = sv.logic : !hw.inout<uarray<16xi8>>\n"
        '    sv.verbatim ""\n'
        "    %0 = sv.read_inout %__data : !hw.inout<i8>\n"
        "    hw.output %0 : i8\n"
        "  }\n"
        "}\n"
    )

    top = Memory()
    tree = sr.SRStage()(top)
    tree_s = StructurePass()(tree)
    assert tree_s is tree
    assert ir_type_name(tree_s.ir_top) == "Module"
    assert ir_type_name(top.ir) == "HWModuleOp"
    ir_str = ir_to_str(tree_s.ir_top)
    assert match_lines(ir_str, mlir_module)


def _check_error(top: sr.RawModule, error: str):
    tree = sr.SRStage()(top)
    with pytest.raises(Exception, match=error):
        StructurePass()(tree)


#
# Sort test cases in the order of exceptions in the source code
#


def test_StructurePass_generate_errors():
    from comopy.spyre import CircuitObject

    # Unsupported SPYRE type
    class Unsupported(sr.RawModule):
        @sr.build
        def build_all(s):
            s.a = CircuitObject()

    _check_error(Unsupported(), r"Unsupported .* 'CircuitObject'")


def test_StructurePass_get_ir_type_errors():
    # Localparam width for port
    class LocalParamWidthPort(sr.RawModule):
        @sr.build
        def build_all(s):
            s.WIDTH = sr.LocalParam(8)
            s.in_ = sr.Input(s.WIDTH)
            s.out = sr.Output(s.WIDTH)

    _check_error(LocalParamWidthPort(), r"port .* cannot .* by a localparam")

    # Localparam in width expression for port
    class LocalParamWidthExprPort(sr.RawModule):
        @sr.build
        def build_all(s):
            s.WIDTH = sr.LocalParam(8)
            s.in_ = sr.Input(s.WIDTH * 2)
            s.out = sr.Output(s.WIDTH * 2)

    _check_error(LocalParamWidthExprPort(), r"only .* by module parameters")


def test_StructurePass_declare_type_errors():
    class Struct(sr.PackedStruct):
        a = sr.Logic(8)

    class ReDeclare(sr.RawModule):
        class Struct(sr.PackedStruct):
            b = sr.Logic(8)

        @sr.build
        def build_all(s):
            s.struct1 = Struct()
            s.struct2 = s.Struct()

    _check_error(ReDeclare(), r"Type 'Struct' already declared with different")


def test_StructurePass_LocalParam_errors():
    # LocalParam referencing another LocalParam
    class LocalParamRef(sr.RawModule):
        @sr.build
        def build_all(s):
            s.SIZE = sr.LocalParam(8)
            s.DEPTH = s.SIZE * 2

    _check_error(LocalParamRef(), r"Invalid expression .* localparam 'DEPTH'")


class State(sr.EnumBase):
    IDLE = 0
    BUSY = 1
    DONE = 2


class Color(sr.EnumBase):
    RED = 0
    GREEN = 1
    BLUE = 2


def test_StructurePass_ModuleInst_enum_errors():
    # Input: vec -> enum
    class BadEnumInput(sr.RawModule):
        class SubModule(sr.RawModule):
            @sr.build
            def build_all(s):
                s.state_in = State().input()
                s.state_out = State().output()
                s.state_out @= s.state_in

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(2)
            s.out = sr.Output(2)
            s.sub = s.SubModule(s.in_)
            s.out @= s.sub.state_out

    _check_error(BadEnumInput(), r"port 'state_in' requires the same enum")

    # Output: enum -> enum (different enums)
    class BadEnumOutput(sr.RawModule):
        class SubModule(sr.RawModule):
            @sr.build
            def build_all(s):
                s.state_in = State().input()
                s.state_out = State().output()
                s.state_out @= s.state_in

        @sr.build
        def build_all(s):
            s.in_ = State().input()
            s.out = Color().output()
            s.sub = s.SubModule(s.in_, s.out)

    _check_error(BadEnumOutput(), r"port 'state_out'.* requires the same enum")


def test_StructurePass_ModuleInst_param_width_errors():
    # Input: Parameterized width -> fixed width
    class InputPW2FW(sr.RawModule):
        class SubModule(sr.RawModule):
            @sr.build
            def build_all(s):
                s.in_ = sr.Input(8)
                s.out = sr.Output(8)
                s.out @= s.in_

        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(s.WIDTH)
            s.out = sr.Output(s.WIDTH)
            s.sub = s.SubModule(s.in_)
            s.out @= 0

    _check_error(InputPW2FW(), r"width mismatch for input port 'in_'")

    # Input: Parameterized width -> specialized fixed width
    class InputPW2SpecFW(sr.RawModule):
        class SubModule(sr.RawModule):
            DW = sr.ModuleParam(16)

            @sr.build
            def build_all(s):
                s.in_ = sr.Input(s.DW)
                s.out = sr.Output(s.DW)
                s.out @= s.in_

        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(s.WIDTH)
            s.out = sr.Output(s.WIDTH)
            s.sub = s.SubModule(s.in_, DW=8)
            s.out @= 0

    _check_error(InputPW2SpecFW(), r"width mismatch for input port 'in_'")

    # Input: Fixed width -> parameterized width
    class InputFW2PW(sr.RawModule):
        class SubModule(sr.RawModule):
            DW = sr.ModuleParam(8)

            @sr.build
            def build_all(s):
                s.in_ = sr.Input(s.DW)
                s.out = sr.Output(s.DW)
                s.out @= s.in_

        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.sub = s.SubModule(s.in_, DW=s.WIDTH)
            s.out @= 0

    _check_error(InputFW2PW(), r"width mismatch for input port 'in_'")

    # Input: Parameterized width -> parameterized width (different parameters)
    class InputPW2PW(sr.RawModule):
        class SubModule(sr.RawModule):
            DW = sr.ModuleParam(8)

            @sr.build
            def build_all(s):
                s.in_ = sr.Input(s.DW)
                s.out = sr.Output(s.DW)
                s.out @= s.in_

        W1 = sr.ModuleParam(8)
        W2 = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(s.W1)
            s.out = sr.Output(s.W1)
            s.sub = s.SubModule(s.in_, DW=s.W2)
            s.out @= 0

    _check_error(InputPW2PW(), r"width mismatch for input port 'in_'")

    # Output: Fixed width -> parameterized width
    class OutputFW2PW(sr.RawModule):
        class SubModule(sr.RawModule):
            @sr.build
            def build_all(s):
                s.in_ = sr.Input(8)
                s.out = sr.Output(8)
                s.out @= s.in_

        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(s.WIDTH)
            s.sub = s.SubModule(s.in_, s.out)

    _check_error(OutputFW2PW(), r"width mismatch for output port 'out'")

    # Output: Specialized fixed width -> parameterized width
    class OutputSpecFW2PW(sr.RawModule):
        class SubModule(sr.RawModule):
            DW = sr.ModuleParam(16)

            @sr.build
            def build_all(s):
                s.in_ = sr.Input(8)
                s.out = sr.Output(s.DW)
                s.out @= s.in_

        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(s.WIDTH)
            s.sub = s.SubModule(s.in_, s.out, DW=8)

    _check_error(OutputSpecFW2PW(), r"width mismatch for output port 'out'")

    # Output: Parameterized width -> fixed width
    class OutputPW2FW(sr.RawModule):
        class SubModule(sr.RawModule):
            DW = sr.ModuleParam(8)

            @sr.build
            def build_all(s):
                s.in_ = sr.Input(8)
                s.out = sr.Output(s.DW)
                s.out @= s.in_

        WIDTH = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(8)
            s.sub = s.SubModule(s.in_, s.out, DW=s.WIDTH)

    _check_error(OutputPW2FW(), r"width mismatch for output port 'out'")

    # Output: Parameterized width -> parameterized width (different parameters)
    class OutputPW2PW(sr.RawModule):
        class SubModule(sr.RawModule):
            DW = sr.ModuleParam(8)

            @sr.build
            def build_all(s):
                s.in_ = sr.Input(8)
                s.out = sr.Output(s.DW)
                s.out @= s.in_

        W1 = sr.ModuleParam(8)
        W2 = sr.ModuleParam(8)

        @sr.build
        def build_all(s):
            s.in_ = sr.Input(8)
            s.out = sr.Output(s.W1)
            s.sub = s.SubModule(s.in_, s.out, DW=s.W2)

    _check_error(OutputPW2PW(), r"width mismatch for output port 'out'")


# Print all error messages by replacing _check_error
#
def _print_structure_error(top: sr.RawModule, error: str):
    tree = sr.SRStage()(top)
    try:
        StructurePass()(tree)
    except Exception as e:
        print(e)


def print_StructurePass_errors():
    global _check_error
    orig_check_error = _check_error
    _check_error = _print_structure_error
    test_StructurePass_generate_errors()
    test_StructurePass_get_ir_type_errors()
    test_StructurePass_declare_type_errors()
    test_StructurePass_LocalParam_errors()
    test_StructurePass_ModuleInst_enum_errors()
    test_StructurePass_ModuleInst_param_width_errors()
    _check_error = orig_check_error
