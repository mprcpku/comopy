# Tests for SPYRE structural element: localparam
#

import pytest

from comopy import *
from comopy.bits import Bits, b16, b32


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(ir_config=IRConfig.debug()):
        yield


GLOBAL_INT = 100
GLOBAL_BITS = b16(0xABCD)


# Test local parameter value.
class TestLocalParamValue(BaseTestCase):
    class IO(IOStruct):
        in_ = Input(32)
        out = Output(32)

    # Bits local parameter
    #
    class BitsLocalParam(RawModule):
        @build
        def build_all(s):
            s.VALUE = LocalParam(b16(0x1234))
            s.in_ = Input(32)
            s.out = Output(32)

            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(16)
            s.f = Logic(16)
            s.flag1 = Logic()

            s.out[:16] @= s.VALUE
            s.out[16:] @= s.in_[:16]

        @comb
        def update(s):
            s.a /= s.in_[:16] & s.VALUE  # binary
            s.b /= ~s.VALUE & 0xFF  # unary, literal const
            s.c /= (s.VALUE << 1) + (b16(1) << (s.VALUE & 0xF))  # shift, shamt
            s.d /= s.VALUE + GLOBAL_BITS  # global constant
            s.e /= s.in_[s.VALUE & 0xF : (s.VALUE & 0xF) + 16]  # slice
            s.f /= s.in_[s.VALUE & 0xF, 16]  # part-select
            s.flag1 /= s.in_[s.VALUE & 0xF]  # index

    TV_bits = [IO(), (0, 0x1234), (0xFFFF, 0xFFFF1234)]
    SV_bits = (
        "module BitsLocalParam(\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [31:0] __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [15:0] VALUE = 4660;\n"
        "  localparam [15:0] GLOBAL_BITS = 43981;\n"
        "\n"
        "  logic      [15:0] a;\n"
        "  logic      [15:0] b;\n"
        "  logic      [15:0] c;\n"
        "  logic      [15:0] d;\n"
        "  logic      [15:0] e;\n"
        "  logic      [15:0] f;\n"
        "  logic             flag1;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out[15:0] = VALUE;\n"
        "  assign __out[31:16] = in_[15:0];\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = in_[15:0] & VALUE;\n"
        "    b = ~VALUE & 16'hFF;\n"
        "    c = (VALUE << 1) + (16'h1 << (VALUE & 16'hF));\n"
        "    d = VALUE + GLOBAL_BITS;\n"
        "    e = in_[(VALUE & 16'hF) + 16'h10 - 16'h1 : VALUE & 16'hF];\n"
        "    f = in_[VALUE & 16'hF +: 16];\n"
        "    flag1 = in_[(VALUE & 16'hF)];\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_bits_localparam(self):
        self.simulate(self.BitsLocalParam(), self.TV_bits)
        self.translate(self.BitsLocalParam(), self.SV_bits)

    # Integer local parameter
    #
    class IntLocalParam(RawModule):
        @build
        def build_all(s):
            s.VALUE = LocalParam(123)
            s.NEG = LocalParam(-123)
            s.in_ = Input(32)
            s.out = Output(32)

            s.a = Logic(32)
            s.b = Logic(32)
            s.c = Logic(32)
            s.d = Logic(32)
            s.e = Logic(16)
            s.f = Logic(16)
            s.flag1 = Logic()
            s.flag2 = Logic()

            s.out @= s.NEG

        @comb
        def update(s):
            s.a /= s.in_ & s.VALUE  # binary
            s.b /= ~s.VALUE & 0xFF  # unary, literal const
            s.c /= (s.VALUE << 1) + (b32(1) << (s.VALUE & 0xF))  # shift, shamt
            s.d /= s.VALUE + GLOBAL_INT  # global constant
            s.e /= s.in_[s.VALUE & 0xF : (s.VALUE & 0xF) + 16]  # slice
            s.f /= s.in_[s.VALUE & 0xF, 16]  # part-select
            s.flag1 /= s.in_[s.VALUE & 0xF]  # index
            s.flag2 /= s.in_[s.VALUE & 0xF, s.VALUE & 0xF].P  # part width

    TV_int = [IO(), (0, -123), (0xABCD0000, -123)]
    SV_int = (
        "module IntLocalParam(\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [31:0] __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [31:0] VALUE = 123;\n"
        "  localparam [31:0] NEG = -123;\n"
        "  localparam [31:0] GLOBAL_INT = 100;\n"
        "\n"
        "  logic      [31:0] a;\n"
        "  logic      [31:0] b;\n"
        "  logic      [31:0] c;\n"
        "  logic      [31:0] d;\n"
        "  logic      [15:0] e;\n"
        "  logic      [15:0] f;\n"
        "  logic             flag1;\n"
        "  logic             flag2;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = NEG;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = in_ & VALUE;\n"
        "    b = ~VALUE & 32'hFF;\n"
        "    c = (VALUE << 1) + (32'h1 << (VALUE & 32'hF));\n"
        "    d = VALUE + GLOBAL_INT;\n"
        "    e = in_[(VALUE & 15) + 16 - 1 : VALUE & 15];\n"
        "    f = in_[VALUE & 15 +: 16];\n"
        "    flag1 = in_[(VALUE & 15)];\n"
        "    flag2 = ^in_[VALUE & 15 +: VALUE & 15];\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_int_localparam(self):
        self.simulate(self.IntLocalParam(), self.TV_int)
        self.translate(self.IntLocalParam(), self.SV_int)

    # Cast integer localparam to other widths
    #
    class CastIntLocalParam(RawModule):
        @build
        def build_all(s):
            s.VALUE = LocalParam(123)
            s.in_ = Input(32)
            s.out = Output(32)

            s.low = Logic(16)
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

            s.out @= s.VALUE  # assignment

        @comb
        def update(s):
            s.low /= s.VALUE  # assignment
            s.a /= s.in_[:16] & s.VALUE  # binary
            s.b /= ~s.VALUE & 0xFF  # unary, literal const
            s.c /= (s.VALUE << 1) + (b16(1) << (s.VALUE & 0xF))  # shift, shamt
            s.d /= s.VALUE + GLOBAL_INT  # global constant

    TV_cast_int = [IO(), (0, 123), (0xABCD0000, 123)]
    SV_cast_int = (
        "module CastIntLocalParam(\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [31:0] __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [31:0] VALUE = 123;\n"
        "  localparam [31:0] GLOBAL_INT = 100;\n"
        "\n"
        "  logic      [15:0] low;\n"
        "  logic      [15:0] a;\n"
        "  logic      [15:0] b;\n"
        "  logic      [15:0] c;\n"
        "  logic      [15:0] d;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = VALUE;\n"
        "\n"
        "  // @comb update()\n"
        "  wire       [31:0] _GEN = VALUE << 1;\n"
        "  wire       [31:0] _GEN_0 = VALUE & 32'hF;\n"
        "  always_comb begin\n"
        "    low = VALUE;\n"
        "    a = in_[15:0] & VALUE[15:0];\n"
        "    b = ~VALUE & 32'hFF;\n"
        "    c = _GEN[15:0] + (16'h1 << _GEN_0[15:0]);\n"
        "    d = VALUE + GLOBAL_INT;\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_cast_int_localparam(self):
        self.simulate(self.CastIntLocalParam(), self.TV_cast_int)
        self.translate(self.CastIntLocalParam(), self.SV_cast_int)

    class ExprLocalParam(RawModule):
        DEPTH = ModuleParam(256)

        @build
        def build_all(s):
            s.SIZE = s.DEPTH  # assign
            s.ADDR_WIDTH = clog2(s.DEPTH)  # clog2()

            s.in_ = Input(32)
            s.out = Output(32)
            s.out @= s.in_ + s.SIZE

    TV_expr = [IO(), (0, 256), (0xFFFF0000, 0xFFFF0100)]
    SV_expr = (
        "module ExprLocalParam\n"
        "  #(parameter DEPTH = 256) (\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [31:0] __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [31:0] SIZE = DEPTH;\n"
        "  localparam [31:0] ADDR_WIDTH = $clog2($unsigned(DEPTH));\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in_ + SIZE;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_expr_localparam(self):
        self.simulate(self.ExprLocalParam(), self.TV_expr)
        self.translate(self.ExprLocalParam(), self.SV_expr)


# Test parameterized width of local parameter.
class TestParamWidthLP(BaseTestCase):
    class IO8(IOStruct):
        in1 = Input(8)
        in2 = Input(8)
        out = Output(8)

    class IO16(IOStruct):
        in1 = Input(16)
        in2 = Input(16)
        out = Output(16)

    # Assignments from parameterized width local parameter
    #
    class ParamWidthLPAssign(RawModule):
        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.VALUE1 = LocalParam(Bits(s.WIDTH, 0xAB))
            s.VALUE2 = LocalParam(Bits(s.WIDTH * 2, 0x100))
            s.in1 = Input(s.WIDTH)
            s.in2 = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.tmp1 = Logic(s.WIDTH)
            s.tmp2 = Logic(s.WIDTH * 2)

            s.out @= s.VALUE1

        @comb
        def update(s):
            s.tmp1 /= s.VALUE1
            s.tmp2 /= s.VALUE2

    TV_assign8 = [IO8(), (0, 0, 0xAB), (0xFF, 0xFF, 0xAB)]
    TV_assign16 = [IO16(), (0, 0, 0xAB), (0xFFFF, 0xFFFF, 0xAB)]
    SV_assign = (
        "module ParamWidthLPAssign\n"
        "  #(parameter WIDTH = 8) (\n"
        "  input  [WIDTH - 1:0] in1,\n"
        "                       in2,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [WIDTH - 1:0]     __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [WIDTH - 1:0]     VALUE1 = 171;\n"
        "  localparam [WIDTH * 2 - 1:0] VALUE2 = 256;\n"
        "\n"
        "  logic      [WIDTH - 1:0]     tmp1;\n"
        "  logic      [WIDTH * 2 - 1:0] tmp2;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = VALUE1;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    tmp1 = VALUE1;\n"
        "    tmp2 = VALUE2;\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_lp_assign(self):
        # Default width
        self.simulate(self.ParamWidthLPAssign(), self.TV_assign8)
        self.translate(self.ParamWidthLPAssign(), self.SV_assign)
        # WIDTH=16
        self.simulate(self.ParamWidthLPAssign(WIDTH=16), self.TV_assign16)
        self.translate(self.ParamWidthLPAssign(WIDTH=16), self.SV_assign)

    # Operations containing parameterized width local parameter
    #
    class ParamWidthLPOps(RawModule):
        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.VALUE = LocalParam(Bits(s.WIDTH, 1))
            s.in1 = Input(s.WIDTH)
            s.in2 = Input(s.WIDTH)
            s.out = Output(s.WIDTH)

            s.a = Logic(s.WIDTH)
            s.b = Logic(s.WIDTH)
            s.c = Logic(s.WIDTH)
            s.d = Logic(s.WIDTH)
            s.flag1 = Logic()
            s.flag2 = Logic()
            s.flag3 = Logic()

            s.out @= s.in1 + s.VALUE  # arithmetic

        @comb
        def update(s):
            s.a /= s.VALUE & s.in2  # bitwise
            s.b /= ~s.VALUE | -s.VALUE | +s.VALUE  # unary
            s.c /= (s.VALUE << s.in1) + (s.in2.S >> s.VALUE)  # shift
            s.d /= s.VALUE if s.in1 > s.in2 else s.in1  # conditional
            s.flag1 /= (not s.VALUE) & Bool(s.VALUE)  # bool-bit
            s.flag2 /= Bool(s.VALUE and s.in1 or s.VALUE)  # boolean
            s.flag3 /= s.in1 != s.VALUE and s.VALUE.S > s.in2.S  # compare

    TV_ops8 = [IO8(), (0, 0, 1), (0xFF, 0xFF, 0)]
    TV_ops16 = [IO16(), (0, 0, 1), (0xFFFF, 0xFFFF, 0)]
    SV_ops = (
        "module ParamWidthLPOps\n"
        "  #(parameter WIDTH = 8) (\n"
        "  input  [WIDTH - 1:0] in1,\n"
        "                       in2,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [WIDTH - 1:0] __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [WIDTH - 1:0] VALUE = 1;\n"
        "  localparam [WIDTH - 1:0] __LP0 = -1;\n"
        "  localparam [WIDTH - 1:0] __LP1 = 0;\n"
        "\n"
        "  logic      [WIDTH - 1:0] a;\n"
        "  logic      [WIDTH - 1:0] b;\n"
        "  logic      [WIDTH - 1:0] c;\n"
        "  logic      [WIDTH - 1:0] d;\n"
        "  logic                    flag1;\n"
        "  logic                    flag2;\n"
        "  logic                    flag3;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in1 + VALUE;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = VALUE & in2;\n"
        "    b = VALUE ^ __LP0 | __LP1 - VALUE | VALUE;\n"
        "    c = (VALUE << in1) + $signed($signed(in2) >>> VALUE);\n"
        "    d = in1 > in2 ? VALUE : in1;\n"
        "    flag1 = ~(VALUE != __LP1) & VALUE != __LP1;\n"
        "    flag2 = VALUE != __LP1 & in1 != __LP1 | VALUE != __LP1;\n"
        "    flag3 = in1 != VALUE & $signed(VALUE) > $signed(in2);\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_lp_ops(self):
        # Default width
        self.simulate(self.ParamWidthLPOps(), self.TV_ops8)
        self.translate(self.ParamWidthLPOps(), self.SV_ops)
        # WIDTH=16
        self.simulate(self.ParamWidthLPOps(WIDTH=16), self.TV_ops16)
        self.translate(self.ParamWidthLPOps(WIDTH=16), self.SV_ops)

    # Operations containing parameterized width local parameter and integer
    #
    class ParamWidthLPOpInt(RawModule):
        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.VALUE = LocalParam(Bits(s.WIDTH, 1))
            s.in1 = Input(s.WIDTH)
            s.in2 = Input(s.WIDTH)
            s.out = Output(s.WIDTH)

            s.a = Logic(s.WIDTH)
            s.b = Logic(s.WIDTH)
            s.c = Logic(s.WIDTH)
            s.d = Logic(s.WIDTH)
            s.flag1 = Logic()
            s.flag2 = Logic()

            s.out @= s.VALUE + 1  # arithmetic

        @comb
        def update(s):
            s.a /= 0xFF & s.VALUE  # bitwise
            s.b /= (s.VALUE << 1) + (s.VALUE.S >> 2)  # shift, int shamt
            s.c /= s.VALUE if s.in1 else 0  # conditional, else int
            s.d /= -1 if s.in1 else s.VALUE  # conditional, then int
            s.flag1 /= Bool(s.VALUE and 123 or s.VALUE)  # boolean
            s.flag2 /= 1 != s.VALUE and s.VALUE.S > -123  # compare

    TV_op_int8 = [IO8(), (0, 0, 2), (0xFF, 0xFF, 2)]
    TV_op_int16 = [IO16(), (0, 0, 2), (0xFFFF, 0xFFFF, 2)]
    SV_op_int = (
        "module ParamWidthLPOpInt\n"
        "  #(parameter WIDTH = 8) (\n"
        "  input  [WIDTH - 1:0] in1,\n"
        "                       in2,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [WIDTH - 1:0] __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [WIDTH - 1:0] VALUE = 1;\n"
        "  localparam [WIDTH - 1:0] __LP0 = 1;\n"
        "  localparam [WIDTH - 1:0] __LP1 = 255;\n"
        "  localparam [WIDTH - 1:0] __LP2 = 2;\n"
        "  localparam [WIDTH - 1:0] __LP3 = 0;\n"
        "  localparam [WIDTH - 1:0] __LP4 = -1;\n"
        "  localparam [WIDTH - 1:0] __LP5 = -123;\n"
        "\n"
        "  logic      [WIDTH - 1:0] a;\n"
        "  logic      [WIDTH - 1:0] b;\n"
        "  logic      [WIDTH - 1:0] c;\n"
        "  logic      [WIDTH - 1:0] d;\n"
        "  logic                    flag1;\n"
        "  logic                    flag2;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = VALUE + __LP0;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = __LP1 & VALUE;\n"
        "    b = (VALUE << __LP0) + $signed($signed(VALUE) >>> __LP2);\n"
        "    c = in1 != __LP3 ? VALUE : __LP3;\n"
        "    d = in1 != __LP3 ? __LP4 : VALUE;\n"
        "    flag1 = VALUE != __LP3 & (|(32'h7B)) | VALUE != __LP3;\n"
        "    flag2 = __LP0 != VALUE & $signed(VALUE) > $signed(__LP5);\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_lp_op_int(self):
        # Default width
        self.simulate(self.ParamWidthLPOpInt(), self.TV_op_int8)
        self.translate(self.ParamWidthLPOpInt(), self.SV_op_int)
        # WIDTH=16
        self.simulate(self.ParamWidthLPOpInt(WIDTH=16), self.TV_op_int16)
        self.translate(self.ParamWidthLPOpInt(WIDTH=16), self.SV_op_int)
