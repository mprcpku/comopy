# Tests for SPYRE structural element: logic
#

import pytest

from comopy import *


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(ir_config=IRConfig.debug()):
        yield


# Test logic declaration.
class TestLogicDecl(BaseTestCase):
    class LogicDecl(RawModule):
        @build
        def ports(s):
            s.a = Input(4)
            s.b = Input(4)
            s.result = Output(4)
            s.result @= 0

        @build
        def decl(s):
            s.or_val = Logic(4)
            s.and_val = Logic(4)
            s.odd = Logic()

    SV = (
        "module LogicDecl(\n"
        "  input  [3:0] a,\n"
        "               b,\n"
        "  output [3:0] result\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [3:0] __result;\n"
        "\n"
        "  logic [3:0] or_val;\n"
        "  logic [3:0] and_val;\n"
        "  logic       odd;\n"
    )

    def test_logic_decl(self):
        self.translate(self.LogicDecl(), self.SV)


# Test logic typedef with integer width.
class TestLogicIntWidth(BaseTestCase):
    class IO(IOStruct):
        flush = Input()
        in_ = Input(32)
        out = Output(32)

    # Variable declaration and assignment
    #
    class LogicIntWidthAssign(Module):
        class Instruction(Logic):
            _TYPE_WIDTH = 32

        @build
        def build_all(s):
            s.flush = Input()
            s.in_ = Input(32)
            s.out = Output(32)
            s.inst = s.Instruction()
            s.out @= s.inst

        @seq
        def update_ff(s):
            if not s.flush:
                s.inst <<= s.in_

    TV_assign = [
        IO(),
        (0, 0xDB001111, 0xDB001111),
        (0, 0xDB002222, 0xDB002222),
        (1, 0xDB003333, 0xDB002222),
        (0, 0xDB004444, 0xDB004444),
    ]

    SV_assign = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef logic [31:0] Instruction;\n"
        "`endif // _TYPESCOPE_global\n"
        "module LogicIntWidthAssign(\n"
        "  input         clk,\n"
        "                flush,\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [31:0]      __out;\n"
        "\n"
        "  Instruction       inst;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = inst;\n"
        "\n"
        "  // @seq update_ff()\n"
        "  always @(posedge clk) begin\n"
        "    if (~flush)\n"
        "      inst <= in_;\n"
        "  end // always @(posedge)\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_logic_int_width_assign(self):
        self.simulate(self.LogicIntWidthAssign(), self.TV_assign)
        self.translate(self.LogicIntWidthAssign(), self.SV_assign)

    # Port declaration and assignment
    #
    class LogicIntWidthPort(Module):
        class Instruction(Logic):
            _TYPE_WIDTH = 32

        @build
        def build_all(s):
            s.flush = Input()
            s.in_ = s.Instruction().input()
            s.out = s.Instruction().output()
            s.inst = s.Instruction()
            s.out @= s.inst

        @seq
        def update_ff(s):
            if not s.flush:
                s.inst <<= s.in_

    SV_port = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef logic [31:0] Instruction;\n"
        "`endif // _TYPESCOPE_global\n"
        "module LogicIntWidthPort(\n"
        "  input              clk,\n"
        "                     flush,\n"
        "  input  Instruction in_,\n"
        "  output Instruction out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  Instruction __out;\n"
        "\n"
        "  Instruction inst;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = inst;\n"
        "\n"
        "  // @seq update_ff()\n"
        "  always @(posedge clk) begin\n"
        "    if (~flush)\n"
        "      inst <= in_;\n"
        "  end // always @(posedge)\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_logic_def_port(self):
        self.simulate(self.LogicIntWidthPort(), self.TV_assign)
        self.translate(self.LogicIntWidthPort(), self.SV_port)

    # Operations containing logic typedef with integer width
    #
    class LogicIntWidthOps(Module):
        class Data(Logic):
            _TYPE_WIDTH = 32

        @build
        def build_all(s):
            s.flush = Input()
            s.in_ = s.Data().input()
            s.out = s.Data().output()
            s.out @= s.in_ + 1  # input, arithmetic

            s.tmp = Logic(32)
            s.a = s.Data()
            s.b = s.Data()
            s.c = s.Data()
            s.d = s.Data()
            s.flag1 = Logic()
            s.flag2 = Logic()
            s.flag3 = Logic()
            s.N = Logic()
            s.AO = Logic()
            s.NZ = Logic()
            s.P = Logic()
            s.Z = Logic()
            s.ext = Logic(64)

        @comb
        def update(s):
            s.tmp /= s.out - 1  # output, arithmetic
            s.a /= s.in_ & 0xFF  # int, bitwise
            s.b /= ~s.in_ | -s.a | +s.a  # unary
            s.c /= (s.in_ << s.a[:5]) + (s.b >> 2)  # shift
            s.d /= s.c if not s.flush else 0  # conditional
            s.flag1 /= (not s.c) & Bool(s.d)  # bool-bit
            s.flag2 /= Bool(s.a and s.b or s.c)  # boolean
            s.flag3 /= s.a != 0 and s.a.S > s.tmp.S  # compare
            s.N /= s.a.N
            s.AO /= s.b.AO
            s.NZ /= s.c.NZ
            s.P /= s.d.P
            s.Z /= s.out.Z
            s.ext /= s.in_.ext(64)

    TV_ops = [
        IO(),
        (None, 0x00000000, 0x00000001),
        (None, 0x00000001, 0x00000002),
        (None, 0xFFFFFFFF, 0x00000000),
    ]
    SV_ops = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef logic [31:0] Data;\n"
        "`endif // _TYPESCOPE_global\n"
        "module LogicIntWidthOps(\n"
        "  input       clk,\n"
        "              flush,\n"
        "  input  Data in_,\n"
        "  output Data out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  Data         __out;\n"
        "\n"
        "  logic [31:0] tmp;\n"
        "  Data         a;\n"
        "  Data         b;\n"
        "  Data         c;\n"
        "  Data         d;\n"
        "  logic        flag1;\n"
        "  logic        flag2;\n"
        "  logic        flag3;\n"
        "  logic        N;\n"
        "  logic        AO;\n"
        "  logic        NZ;\n"
        "  logic        P;\n"
        "  logic        Z;\n"
        "  logic [63:0] ext;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in_ + 32'h1;\n"
        "\n"
        "  // @comb update()\n"
        "  wire  [31:0] _GEN = a;\n"
        "  wire  [31:0] _GEN_0 = a;\n"
        "  reg   [31:0] _GEN_1;\n"
        "  always_comb begin\n"
        "    tmp = __out - 32'h1;\n"
        "    a = in_ & 32'hFF;\n"
        "    b = ~in_ | 32'h0 - a | a;\n"
        "    c = (in_ << _GEN[4:0]) + (b >> 2);\n"
        "    d = ~flush ? c : 32'h0;\n"
        "    flag1 = ~(|c) & (|d);\n"
        "    flag2 = (|a) & (|b) | (|c);\n"
        "    flag3 = (|a) & $signed(a) > $signed(tmp);\n"
        "    _GEN_1 = $bits(_GEN_0);\n"
        "    N = _GEN_0[_GEN_1 - 1];\n"
        "    AO = &b;\n"
        "    NZ = |c;\n"
        "    P = ^d;\n"
        "    Z = __out == 32'h0;\n"
        "    ext = {32'h0, in_};\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_logic_int_width_ops(self):
        self.simulate(self.LogicIntWidthOps(), self.TV_ops)
        self.translate(self.LogicIntWidthOps(), self.SV_ops)


# TODO Logic with param width
