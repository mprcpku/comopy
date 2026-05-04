# Tests for SPYRE structural element: parameter
#

import pytest

from comopy import *
from comopy.bits import Bits, b8, b16, b32


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(ir_config=IRConfig.debug()):
        yield


# Test parameterized value.
class TestParameterValue(BaseTestCase):
    class IO(IOStruct):
        in_ = Input(32)
        out = Output(32)

    # Bits parameter
    #
    # TODO: bits func, reduce, cat, rep
    class BitsParameter(RawModule):
        VALUE = ModuleParam(b16(1))

        @build
        def build_all(s):
            s.in_ = Input(32)
            s.out = Output(32)
            s.low = Logic(16)
            s.out @= cat(s.in_[16:], s.low)

            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(16)
            s.flag1 = Logic()

        @check
        def check_param(s):
            if s.VALUE > 8:
                raise ValueError("Parameter VALUE must be <= 8.")

        @comb
        def update(s):
            s.low /= s.VALUE  # assignment
            s.a /= s.in_[:16] & s.VALUE  # binary
            s.b /= ~s.VALUE & 0xFF  # unary, literal const
            s.c /= (s.VALUE << 1) + (b16(1) << (s.VALUE + 8))  # shift, shamt
            s.d /= s.in_[s.VALUE : s.VALUE + 16]  # slice
            s.e /= s.in_[s.VALUE, 16]  # part-select
            s.flag1 /= s.in_[s.VALUE]  # index

    TV_bits_default = [IO(), (0, 0x1), (0xABCD0000, 0xABCD0001)]
    TV_bits_v2 = [IO(), (0, 0x2), (0xABCD0000, 0xABCD0002)]
    SV_bits = (
        "module BitsParameter\n"
        "  #(parameter [15:0] VALUE = 1) (\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [31:0] __out;\n"
        "\n"
        "  logic [15:0] low;\n"
        "  logic [15:0] a;\n"
        "  logic [15:0] b;\n"
        "  logic [15:0] c;\n"
        "  logic [15:0] d;\n"
        "  logic [15:0] e;\n"
        "  logic        flag1;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = {in_[31:16], low};\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    low = VALUE;\n"
        "    a = in_[15:0] & VALUE;\n"
        "    b = ~(VALUE) & 16'hFF;\n"
        "    c = (VALUE << 1) + (16'h1 << VALUE + 16'h8);\n"
        "    d = in_[VALUE + 16'h10 - 16'h1 : VALUE];\n"
        "    e = in_[VALUE +: 16];\n"
        "    flag1 = in_[VALUE];\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_bits_param(self):
        self.simulate(self.BitsParameter(), self.TV_bits_default)
        self.simulate(self.BitsParameter(VALUE=b16(2)), self.TV_bits_v2)
        self.translate(self.BitsParameter(), self.SV_bits)

        # Out-of-range parameter value
        with pytest.raises(SRSyntaxError, match="amount 16 is out of range"):
            self.translate(self.BitsParameter(VALUE=b16(8)), self.SV_bits)

        # Constraint check
        with pytest.raises(SRCheckError, match="VALUE must be <= 8"):
            self.check_constraints(self.BitsParameter(VALUE=b16(9)))

    # Integer parameter
    #
    class IntParameter(RawModule):
        VALUE = ModuleParam(15)
        NEG = ModuleParam(-15)

        @build
        def build_all(s):
            s.in_ = Input(32)
            s.out = Output(32)
            s.out @= s.NEG

            s.a = Logic(32)
            s.b = Logic(32)
            s.c = Logic(32)
            s.d = Logic(16)
            s.e = Logic(16)
            s.flag1 = Logic()
            s.flag2 = Logic()

        @comb
        def update(s):
            s.a /= s.in_ & s.VALUE  # binary
            s.b /= ~s.VALUE & 0xFF  # unary, literal const
            s.c /= (s.VALUE << 1) + (b32(1) << (s.VALUE + 16))  # shift, shamt
            s.d /= s.in_[s.VALUE : s.VALUE + 16]  # slice
            s.e /= s.in_[s.VALUE, 16]  # part-select
            s.flag1 /= s.in_[s.VALUE]  # index
            s.flag2 /= s.in_[s.VALUE, s.VALUE].P  # part width

    TV_int_default = [IO(), (0, -15), (0xABCD0000, -15)]
    TV_int_n10 = [IO(), (0, 10), (0xABCD0000, 10)]
    SV_int = (
        "module IntParameter\n"
        "  #(parameter VALUE = 15,\n"
        "    parameter NEG = -15) (\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [31:0] __out;\n"
        "\n"
        "  logic [31:0] a;\n"
        "  logic [31:0] b;\n"
        "  logic [31:0] c;\n"
        "  logic [15:0] d;\n"
        "  logic [15:0] e;\n"
        "  logic        flag1;\n"
        "  logic        flag2;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = NEG;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = in_ & VALUE;\n"
        "    b = ~(VALUE) & 32'hFF;\n"
        "    c = (VALUE << 1) + (32'h1 << VALUE + 32'h10);\n"
        "    d = in_[VALUE + 16 - 1 : VALUE];\n"
        "    e = in_[VALUE +: 16];\n"
        "    flag1 = in_[VALUE];\n"
        "    flag2 = ^in_[VALUE +: VALUE];\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_int_param(self):
        self.simulate(self.IntParameter(), self.TV_int_default)
        self.simulate(self.IntParameter(NEG=10), self.TV_int_n10)
        self.translate(self.IntParameter(), self.SV_int)

        # Out-of-range parameter value
        with pytest.raises(SRSyntaxError, match="amount 32 is out of range"):
            self.translate(self.IntParameter(VALUE=16), self.SV_bits)

    # Cast integer parameter to other widths.
    #
    class CastIntParameter(RawModule):
        VALUE = ModuleParam(1)

        @build
        def build_all(s):
            s.in_ = Input(32)
            s.out = Output(32)
            s.low = Logic(16)
            s.out @= cat(s.in_[16:], s.low)

            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)

        @comb
        def update(s):
            s.low /= s.VALUE  # assignment
            s.a /= s.in_[:16] & s.VALUE  # binary
            s.b /= ~s.VALUE & 0xFF  # unary, literal const
            s.c /= (s.VALUE << 1) + (b16(1) << s.VALUE)  # shift, shamt

    TV_cast_default = [IO(), (0, 1), (0xABCD0000, 0xABCD0001)]
    SV_cast = (
        "module CastIntParameter\n"
        "  #(parameter VALUE = 1) (\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [31:0] __out;\n"
        "\n"
        "  logic [15:0] low;\n"
        "  logic [15:0] a;\n"
        "  logic [15:0] b;\n"
        "  logic [15:0] c;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = {in_[31:16], low};\n"
        "\n"
        "  // @comb update()\n"
        "  wire  [31:0] _VALUE = VALUE;\n"
        "  wire  [31:0] _GEN = VALUE << 1;\n"
        "  wire  [31:0] _VALUE_0 = VALUE;\n"
        "  always_comb begin\n"
        "    low = VALUE;\n"
        "    a = in_[15:0] & _VALUE[15:0];\n"
        "    b = ~(VALUE) & 32'hFF;\n"
        "    c = _GEN[15:0] + (16'h1 << _VALUE_0[15:0]);\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_cast_int_param(self):
        self.simulate(self.CastIntParameter(), self.TV_cast_default)
        self.translate(self.CastIntParameter(), self.SV_cast)

    # Instantiate integer parameters.
    #
    class InstantiateIntParam(RawModule):
        class SubModule(RawModule):
            VALUE = ModuleParam(32)
            DEFAULT = ModuleParam(0)

            @build
            def build_all(s):
                s.data_in = Input(32)
                s.data_out = Output(32)
                s.data_out @= s.data_in + s.VALUE + s.DEFAULT

        @build
        def build_all(s):
            s.in_ = Input(32)
            s.out = Output(32)
            s.submodule = s.SubModule(s.in_, s.out, VALUE=0x42)

    TV_instantiate_int = [IO(), (0, 0x42), (0xABCD0000, 0xABCD0042)]
    SV_instantiate_int = (
        "module InstantiateIntParam(\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [31:0] __out;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(s.in_, s.out, VALUE=0x42)\n"
        "  SubModule #(\n"
        "    .VALUE(66)\n"
        "  ) submodule (\n"
        "    .data_in  (in_),\n"
        "    .data_out (__out)\n"
        "  );\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_instantiate_int_param(self):
        self.simulate(self.InstantiateIntParam(), self.TV_instantiate_int)
        self.translate(self.InstantiateIntParam(), self.SV_instantiate_int)

    # Instantiate Bits parameters.
    #
    class InstantiateBitsParam(RawModule):
        class SubModule(RawModule):
            VALUE = ModuleParam(b16(1))

            @build
            def build_all(s):
                s.data_in = Input(16)
                s.data_out = Output(16)
                s.data_out @= s.data_in + s.VALUE

        @build
        def build_all(s):
            s.in_ = Input(32)
            s.out = Output(32)
            s.submodule = s.SubModule(s.in_[:16], s.out[:16], VALUE=b16(0x42))
            s.out[16:] @= s.in_[16:]

    TV_instantiate_bits = [IO(), (0, 0x42), (0xABCD0000, 0xABCD0042)]
    SV_instantiate_bits = (
        "module SubModule\n"
        "  #(parameter [15:0] VALUE = 1) (\n"
        "  input  [15:0] data_in,\n"
        "  output [15:0] data_out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __data_out;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __data_out = data_in + VALUE;\n"
        "\n"
        "  assign data_out = __data_out;\n"
        "endmodule\n"
        "\n"
        "module InstantiateBitsParam(\n"
        "  input  [31:0] in_,\n"
        "  output [31:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [31:0] __out;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(s.in_[:16], s.out[:16], "
        "VALUE=b16(0x42))\n"
        "  SubModule #(\n"
        "    .VALUE(66)\n"
        "  ) submodule (\n"
        "    .data_in  (in_[15:0]),\n"
        "    .data_out (__out[0 +: 16])\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out[31:16] = in_[31:16];\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_instantiate_bits_param(self):
        self.simulate(self.InstantiateBitsParam(), self.TV_instantiate_bits)
        self.translate(self.InstantiateBitsParam(), self.SV_instantiate_bits)


# Test parameterized width for ports.
class TestParamWidthPort(BaseTestCase):
    class IO(IOStruct):
        in_ = Input(8)
        out = Output(8)

    # Declare parameterized width ports.
    #
    class DeclParamWidthPort(RawModule):
        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.out @= s.in_

    TV_port = [IO(), (0, 0), (0xFF, 0xFF), (0x34, 0x34)]
    SV_port = (
        "module DeclParamWidthPort\n"
        "  #(parameter WIDTH = 8) (\n"
        "  input  [WIDTH - 1:0] in_,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [WIDTH - 1:0] __out;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in_;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_port(self):
        self.simulate(self.DeclParamWidthPort(), self.TV_port)
        self.translate(self.DeclParamWidthPort(), self.SV_port)

    # Specialize parameterized width from integer.
    #
    class SpecParamWidthFromInt(RawModule):
        class SubModule(RawModule):
            DW = ModuleParam(16)

            @build
            def build_all(s):
                s.data_in = Input(s.DW)
                s.data_out = Output(s.DW)
                s.data_out @= s.data_in

        @build
        def build_all(s):
            s.in_ = Input(8)
            s.out = Output(8)
            s.submodule = s.SubModule(s.in_, s.out, DW=8)

    TV_spec_from_int = [IO(), (0, 0), (0xFF, 0xFF), (0x34, 0x34)]
    SV_spec_from_int = (
        "module SubModule\n"
        "  #(parameter DW = 16) (\n"
        "  input  [DW - 1:0] data_in,\n"
        "  output [DW - 1:0] data_out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [DW - 1:0] __data_out;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __data_out = data_in;\n"
        "\n"
        "  assign data_out = __data_out;\n"
        "endmodule\n"
        "\n"
        "module SpecParamWidthFromInt(\n"
        "  input  [7:0] in_,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0] __out;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(s.in_, s.out, DW=8)\n"
        "  SubModule #(\n"
        "    .DW(8)\n"
        "  ) submodule (\n"
        "    .data_in  (in_),\n"
        "    .data_out (__out)\n"
        "  );\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_spec_param_width_from_int(self):
        self.simulate(self.SpecParamWidthFromInt(), self.TV_spec_from_int)
        self.translate(self.SpecParamWidthFromInt(), self.SV_spec_from_int)

    # Specialize parameterized width expression from integer.
    #
    class SpecParamExprWidthFromInt(RawModule):
        class SubModule(RawModule):
            DW = ModuleParam(16)

            @build
            def build_all(s):
                s.in_ = Input(s.DW)

                # +
                s.out1 = Output(s.DW + 1)
                s.out1 @= 0

                # *, -
                s.out2 = Output(s.DW * 2 - 2)
                s.out2 @= 0

                # //, &
                s.out3 = Output((s.DW // 2) & 0xF)
                s.out3 @= 0

                # %, ^
                s.out4 = Output((s.DW % 3) ^ 1)
                s.out4 @= 0

                # <<, >>, |
                s.out5 = Output((s.DW << 2) | (s.DW >> 2))
                s.out5 @= 0

                # clog2
                s.out6 = Output(clog2(s.DW))
                s.out6 @= 0

        @build
        def build_all(s):
            s.in_ = Input(8)
            s.out = Output(8)
            s.submodule = s.SubModule(s.in_, DW=8)
            s.out @= 0

    TV_spec_expr = [IO(), (0, 0), (0xFF, 0), (0x34, 0)]
    SV_spec_expr_from_int = (
        "module SubModule\n"
        "  #(parameter DW = 16) (\n"
        "  input  [DW - 1:0]                                    in_,\n"
        "  output [DW:0]                                        out1,\n"
        "  output [DW * 2 - 3:0]                                out2,\n"
        "  output [($unsigned(DW) / $unsigned(2) & 15) - 1:0]   out3,\n"
        "  output [($unsigned(DW) % $unsigned(3) ^ 1) - 1:0]    out4,\n"
        "  output [(DW * 4 | $signed(DW) >>> $signed(2)) - 1:0] out5,\n"
        "  output [$clog2($unsigned(DW)) - 1:0]                 out6\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [DW:0]                        __out1;\n"
        "  logic      [DW * 2 - 3:0]                __out2;\n"
        "  logic      [($unsigned(DW) / $unsigned(2) & 15) - 1:0] __out3;\n"
        "  logic      [($unsigned(DW) % $unsigned(3) ^ 1) - 1:0] __out4;\n"
        "  logic      [(DW * 4 | $signed(DW) >>> $signed(2)) - 1:0] __out5;\n"
        "  logic      [$clog2($unsigned(DW)) - 1:0] __out6;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [DW:0]                        __LP0 = 0;\n"
        "  localparam [DW * 2 - 3:0]                __LP1 = 0;\n"
        "  localparam [($unsigned(DW) / $unsigned(2) & 15) - 1:0] __LP2 = 0;\n"
        "  localparam [($unsigned(DW) % $unsigned(3) ^ 1) - 1:0] __LP3 = 0;\n"
        "  localparam [(DW * 4 | $signed(DW) >>> $signed(2)) - 1:0] "
        "__LP4 = 0;\n"
        "  localparam [$clog2($unsigned(DW)) - 1:0] __LP5 = 0;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out1 = __LP0;\n"
        "  assign __out2 = __LP1;\n"
        "  assign __out3 = __LP2;\n"
        "  assign __out4 = __LP3;\n"
        "  assign __out5 = __LP4;\n"
        "  assign __out6 = __LP5;\n"
        "\n"
        "  assign out1 = __out1;\n"
        "  assign out2 = __out2;\n"
        "  assign out3 = __out3;\n"
        "  assign out4 = __out4;\n"
        "  assign out5 = __out5;\n"
        "  assign out6 = __out6;\n"
        "endmodule\n"
        "\n"
        "module SpecParamExprWidthFromInt(\n"
        "  input  [7:0] in_,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]  __out;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(s.in_, DW=8)\n"
        "  logic [8:0]  __submodule__out1;\n"
        "  logic [13:0] __submodule__out2;\n"
        "  logic [3:0]  __submodule__out3;\n"
        "  logic [2:0]  __submodule__out4;\n"
        "  logic [33:0] __submodule__out5;\n"
        "  logic [2:0]  __submodule__out6;\n"
        "  SubModule #(\n"
        "    .DW(8)\n"
        "  ) submodule (\n"
        "    .in_  (in_),\n"
        "    .out1 (__submodule__out1),\n"
        "    .out2 (__submodule__out2),\n"
        "    .out3 (__submodule__out3),\n"
        "    .out4 (__submodule__out4),\n"
        "    .out5 (__submodule__out5),\n"
        "    .out6 (__submodule__out6)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = 8'h0;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_spec_param_expr_width_from_int(self):
        self.simulate(self.SpecParamExprWidthFromInt(), self.TV_spec_expr)
        self.translate(
            self.SpecParamExprWidthFromInt(), self.SV_spec_expr_from_int
        )

    # Specialize parameterized width expression from module parameter.
    #
    class SpecParamExprWidthFromParam(RawModule):
        class SubModule(RawModule):
            DW = ModuleParam(16)

            @build
            def build_all(s):
                s.in_ = Input(s.DW)

                # +
                s.out1 = Output(s.DW + 1)
                s.out1 @= 0

                # *, -
                s.out2 = Output(s.DW * 2 - 2)
                s.out2 @= 0

                # //, &
                s.out3 = Output((s.DW // 2) & 0xF)
                s.out3 @= 0

                # %, ^
                s.out4 = Output((s.DW % 3) ^ 1)
                s.out4 @= 0

                # <<, >>, |
                s.out5 = Output((s.DW << 2) | (s.DW >> 2))
                s.out5 @= 0

                # clog2
                s.out6 = Output(clog2(s.DW))
                s.out6 @= 0

        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.submodule = s.SubModule(s.in_, DW=s.WIDTH)
            s.out @= 0

    SV_spec_expr_from_param = (
        "module SubModule\n"
        "  #(parameter DW = 16) (\n"
        "  input  [DW - 1:0]                                    in_,\n"
        "  output [DW:0]                                        out1,\n"
        "  output [DW * 2 - 3:0]                                out2,\n"
        "  output [($unsigned(DW) / $unsigned(2) & 15) - 1:0]   out3,\n"
        "  output [($unsigned(DW) % $unsigned(3) ^ 1) - 1:0]    out4,\n"
        "  output [(DW * 4 | $signed(DW) >>> $signed(2)) - 1:0] out5,\n"
        "  output [$clog2($unsigned(DW)) - 1:0]                 out6\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [DW:0]                        __out1;\n"
        "  logic      [DW * 2 - 3:0]                __out2;\n"
        "  logic      [($unsigned(DW) / $unsigned(2) & 15) - 1:0] __out3;\n"
        "  logic      [($unsigned(DW) % $unsigned(3) ^ 1) - 1:0] __out4;\n"
        "  logic      [(DW * 4 | $signed(DW) >>> $signed(2)) - 1:0] __out5;\n"
        "  logic      [$clog2($unsigned(DW)) - 1:0] __out6;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [DW:0]                        __LP0 = 0;\n"
        "  localparam [DW * 2 - 3:0]                __LP1 = 0;\n"
        "  localparam [($unsigned(DW) / $unsigned(2) & 15) - 1:0] __LP2 = 0;\n"
        "  localparam [($unsigned(DW) % $unsigned(3) ^ 1) - 1:0] __LP3 = 0;\n"
        "  localparam [(DW * 4 | $signed(DW) >>> $signed(2)) - 1:0] "
        "__LP4 = 0;\n"
        "  localparam [$clog2($unsigned(DW)) - 1:0] __LP5 = 0;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out1 = __LP0;\n"
        "  assign __out2 = __LP1;\n"
        "  assign __out3 = __LP2;\n"
        "  assign __out4 = __LP3;\n"
        "  assign __out5 = __LP4;\n"
        "  assign __out6 = __LP5;\n"
        "\n"
        "  assign out1 = __out1;\n"
        "  assign out2 = __out2;\n"
        "  assign out3 = __out3;\n"
        "  assign out4 = __out4;\n"
        "  assign out5 = __out5;\n"
        "  assign out6 = __out6;\n"
        "endmodule\n"
        "\n"
        "module SpecParamExprWidthFromParam\n"
        "  #(parameter WIDTH = 8) (\n"
        "  input  [WIDTH - 1:0] in_,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [WIDTH - 1:0]                    __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [WIDTH - 1:0]                    __LP0 = 0;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(s.in_, DW=s.WIDTH)\n"
        "  logic      [WIDTH:0]                        __submodule__out1;\n"
        "  logic      [WIDTH * 2 - 3:0]                __submodule__out2;\n"
        "  logic      [($unsigned(WIDTH) / $unsigned(2) & 15) - 1:0] "
        "__submodule__out3;\n"
        "  logic      [($unsigned(WIDTH) % $unsigned(3) ^ 1) - 1:0] "
        "__submodule__out4;\n"
        "  logic      [(WIDTH * 4 | $signed(WIDTH) >>> $signed(2)) - 1:0] "
        "__submodule__out5;\n"
        "  logic      [$clog2($unsigned(WIDTH)) - 1:0] __submodule__out6;\n"
        "  SubModule #(\n"
        "    .DW(WIDTH)\n"
        "  ) submodule (\n"
        "    .in_  (in_),\n"
        "    .out1 (__submodule__out1),\n"
        "    .out2 (__submodule__out2),\n"
        "    .out3 (__submodule__out3),\n"
        "    .out4 (__submodule__out4),\n"
        "    .out5 (__submodule__out5),\n"
        "    .out6 (__submodule__out6)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = __LP0;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_spec_param_expr_width_from_param(self):
        self.simulate(self.SpecParamExprWidthFromParam(), self.TV_spec_expr)
        self.translate(
            self.SpecParamExprWidthFromParam(), self.SV_spec_expr_from_param
        )

    # Specialize parameterized width expression from parameter and integer.
    #
    class SpecParamExprWidthFromMixed(RawModule):
        class SubModule(RawModule):
            DW = ModuleParam(16)
            N = ModuleParam(2)

            @build
            def build_all(s):
                s.in_ = Input(s.DW)

                # +
                s.out1 = Output(s.DW - s.N)
                s.out1 @= 0

                # *, -
                s.out2 = Output(s.DW * s.N - s.N)
                s.out2 @= 0

                # //, &
                s.out3 = Output((s.DW // s.N) & 0xF)
                s.out3 @= 0

                # %, ^
                s.out4 = Output((s.DW % (s.N + 1)) ^ 1)
                s.out4 @= 0

                # <<, >>, |
                s.out5 = Output((s.DW << s.N) | (s.DW >> s.N))
                s.out5 @= 0

                # clog2
                s.out6 = Output(clog2(s.DW + s.N))
                s.out6 @= 0

        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.submodule = s.SubModule(s.in_, DW=s.WIDTH, N=2)
            s.out @= 0

    SV_spec_expr_from_mixed = (
        "module SubModule\n"
        "  #(parameter DW = 16,\n"
        "    parameter N = 2) (\n"
        "  input  [DW - 1:0]                                     in_,\n"
        "  output [N * -1 + DW - 1:0]                            out1,\n"
        "  output [DW * N + N * -1 - 1:0]                        out2,\n"
        "  output [($unsigned(DW) / $unsigned(N) & 15) - 1:0]    out3,\n"
        "  output [($unsigned(DW) % $unsigned(N + 1) ^ 1) - 1:0] out4,\n"
        "  output [(DW << N | $signed(DW) >>> $signed(N)) - 1:0] out5,\n"
        "  output [$clog2($unsigned(DW + N)) - 1:0]              out6\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [N * -1 + DW - 1:0]     __out1;\n"
        "  logic      [DW * N + N * -1 - 1:0] __out2;\n"
        "  logic      [($unsigned(DW) / $unsigned(N) & 15) - 1:0] __out3;\n"
        "  logic      [($unsigned(DW) % $unsigned(N + 1) ^ 1) - 1:0] __out4;\n"
        "  logic      [(DW << N | $signed(DW) >>> $signed(N)) - 1:0] __out5;\n"
        "  logic      [$clog2($unsigned(DW + N)) - 1:0] __out6;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [N * -1 + DW - 1:0]     __LP0 = 0;\n"
        "  localparam [DW * N + N * -1 - 1:0] __LP1 = 0;\n"
        "  localparam [($unsigned(DW) / $unsigned(N) & 15) - 1:0] __LP2 = 0;\n"
        "  localparam [($unsigned(DW) % $unsigned(N + 1) ^ 1) - 1:0] "
        "__LP3 = 0;\n"
        "  localparam [(DW << N | $signed(DW) >>> $signed(N)) - 1:0] "
        "__LP4 = 0;\n"
        "  localparam [$clog2($unsigned(DW + N)) - 1:0] __LP5 = 0;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out1 = __LP0;\n"
        "  assign __out2 = __LP1;\n"
        "  assign __out3 = __LP2;\n"
        "  assign __out4 = __LP3;\n"
        "  assign __out5 = __LP4;\n"
        "  assign __out6 = __LP5;\n"
        "\n"
        "  assign out1 = __out1;\n"
        "  assign out2 = __out2;\n"
        "  assign out3 = __out3;\n"
        "  assign out4 = __out4;\n"
        "  assign out5 = __out5;\n"
        "  assign out6 = __out6;\n"
        "endmodule\n"
        "\n"
        "module SpecParamExprWidthFromMixed\n"
        "  #(parameter WIDTH = 8) (\n"
        "  input  [WIDTH - 1:0] in_,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [WIDTH - 1:0]     __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [WIDTH - 1:0]     __LP0 = 0;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(s.in_, DW=s.WIDTH, N=2)\n"
        "  logic      [WIDTH - 3:0]     __submodule__out1;\n"
        "  logic      [WIDTH * 2 - 3:0] __submodule__out2;\n"
        "  logic      [($unsigned(WIDTH) / $unsigned(2) & 15) - 1:0] "
        "__submodule__out3;\n"
        "  logic      [($unsigned(WIDTH) % $unsigned(3) ^ 1) - 1:0] "
        "__submodule__out4;\n"
        "  logic      [(WIDTH * 4 | $signed(WIDTH) >>> $signed(2)) - 1:0] "
        "__submodule__out5;\n"
        "  logic      [$clog2($unsigned(WIDTH + 2)) - 1:0] "
        "__submodule__out6;\n"
        "  SubModule #(\n"
        "    .DW(WIDTH)\n"
        "  ) submodule (\n"
        "    .in_  (in_),\n"
        "    .out1 (__submodule__out1),\n"
        "    .out2 (__submodule__out2),\n"
        "    .out3 (__submodule__out3),\n"
        "    .out4 (__submodule__out4),\n"
        "    .out5 (__submodule__out5),\n"
        "    .out6 (__submodule__out6)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = __LP0;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_spec_param_expr_width_from_mixed(self):
        self.simulate(self.SpecParamExprWidthFromMixed(), self.TV_spec_expr)
        self.translate(
            self.SpecParamExprWidthFromMixed(), self.SV_spec_expr_from_mixed
        )

    # Specialize parameterized width expression from parameter expression.
    #
    class SpecParamExprWidthFromExpr(RawModule):
        class SubModule(RawModule):
            DW = ModuleParam(16)

            @build
            def build_all(s):
                s.in_ = Input(s.DW)

                # +
                s.out1 = Output(s.DW + 1)
                s.out1 @= 0

                # *, -
                s.out2 = Output(s.DW * 2 - 2)
                s.out2 @= 0

                # //, &
                s.out3 = Output((s.DW // 2) & 0xF)
                s.out3 @= 0

                # %, ^
                s.out4 = Output((s.DW % 3) ^ 1)
                s.out4 @= 0

                # <<, >>, |
                s.out5 = Output((s.DW << 2) | (s.DW >> 2))
                s.out5 @= 0

                # clog2
                s.out6 = Output(clog2(s.DW))
                s.out6 @= 0

        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH * 2 - 8)
            s.out = Output(s.WIDTH)
            s.submodule = s.SubModule(s.in_, DW=s.WIDTH * 2 - 8)
            s.out @= 0

    SV_spec_expr_from_expr = (
        "module SubModule\n"
        "  #(parameter DW = 16) (\n"
        "  input  [DW - 1:0]                                    in_,\n"
        "  output [DW:0]                                        out1,\n"
        "  output [DW * 2 - 3:0]                                out2,\n"
        "  output [($unsigned(DW) / $unsigned(2) & 15) - 1:0]   out3,\n"
        "  output [($unsigned(DW) % $unsigned(3) ^ 1) - 1:0]    out4,\n"
        "  output [(DW * 4 | $signed(DW) >>> $signed(2)) - 1:0] out5,\n"
        "  output [$clog2($unsigned(DW)) - 1:0]                 out6\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [DW:0]                        __out1;\n"
        "  logic      [DW * 2 - 3:0]                __out2;\n"
        "  logic      [($unsigned(DW) / $unsigned(2) & 15) - 1:0] __out3;\n"
        "  logic      [($unsigned(DW) % $unsigned(3) ^ 1) - 1:0] __out4;\n"
        "  logic      [(DW * 4 | $signed(DW) >>> $signed(2)) - 1:0] __out5;\n"
        "  logic      [$clog2($unsigned(DW)) - 1:0] __out6;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [DW:0]                        __LP0 = 0;\n"
        "  localparam [DW * 2 - 3:0]                __LP1 = 0;\n"
        "  localparam [($unsigned(DW) / $unsigned(2) & 15) - 1:0] __LP2 = 0;\n"
        "  localparam [($unsigned(DW) % $unsigned(3) ^ 1) - 1:0] __LP3 = 0;\n"
        "  localparam [(DW * 4 | $signed(DW) >>> $signed(2)) - 1:0] "
        "__LP4 = 0;\n"
        "  localparam [$clog2($unsigned(DW)) - 1:0] __LP5 = 0;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out1 = __LP0;\n"
        "  assign __out2 = __LP1;\n"
        "  assign __out3 = __LP2;\n"
        "  assign __out4 = __LP3;\n"
        "  assign __out5 = __LP4;\n"
        "  assign __out6 = __LP5;\n"
        "\n"
        "  assign out1 = __out1;\n"
        "  assign out2 = __out2;\n"
        "  assign out3 = __out3;\n"
        "  assign out4 = __out4;\n"
        "  assign out5 = __out5;\n"
        "  assign out6 = __out6;\n"
        "endmodule\n"
        "\n"
        "module SpecParamExprWidthFromExpr\n"
        "  #(parameter WIDTH = 8) (\n"
        "  input  [WIDTH * 2 - 9:0] in_,\n"
        "  output [WIDTH - 1:0]     out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [WIDTH - 1:0]      __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [WIDTH - 1:0]      __LP0 = 0;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(s.in_, DW=s.WIDTH * 2 - 8)\n"
        "  logic      [WIDTH * 2 - 8:0]  __submodule__out1;\n"
        "  logic      [WIDTH * 4 - 19:0] __submodule__out2;\n"
        "  logic      [($unsigned(WIDTH * 2 - 8) / $unsigned(2) & 15) - 1:0] "
        "__submodule__out3;\n"
        "  logic      [($unsigned(WIDTH * 2 - 8) % $unsigned(3) ^ 1) - 1:0] "
        "__submodule__out4;\n"
        "  logic      [(WIDTH * 8 - 32 | $signed(WIDTH * 2 - 8) "
        ">>> $signed(2)) - 1:0]\n"
        "    __submodule__out5;\n"
        "  logic      [$clog2($unsigned(WIDTH * 2 - 8)) - 1:0] "
        "__submodule__out6;\n"
        "  SubModule #(\n"
        "    .DW(WIDTH * 2 - 8)\n"
        "  ) submodule (\n"
        "    .in_  (in_),\n"
        "    .out1 (__submodule__out1),\n"
        "    .out2 (__submodule__out2),\n"
        "    .out3 (__submodule__out3),\n"
        "    .out4 (__submodule__out4),\n"
        "    .out5 (__submodule__out5),\n"
        "    .out6 (__submodule__out6)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = __LP0;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_spec_param_expr_width_from_expr(self):
        self.simulate(self.SpecParamExprWidthFromExpr(), self.TV_spec_expr)
        self.translate(
            self.SpecParamExprWidthFromExpr(), self.SV_spec_expr_from_expr
        )


# Test parameterized width for variables.
class TestParamWidthVar(BaseTestCase):
    class IO(IOStruct):
        in1 = Input(8)
        in2 = Input(8)
        out = Output(8)

    # Parameterized width for variables
    #
    class ParamWidthLogic(RawModule):
        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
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

            s.out @= s.in1 + s.in2  # arithmetic

        @comb
        def update(s):
            s.a /= s.in1 & s.in2  # bitwise
            s.b /= ~s.in1 | -s.in2 | +s.in1  # unary
            s.c /= (s.in1 << s.in2) + (s.in2.S >> s.in1)  # shift
            s.d /= s.in1 if s.in1 > s.in2 else s.in2  # conditional, compare
            s.flag1 /= (not s.in1) & Bool(s.in2)  # bool-bit
            s.flag2 /= Bool(s.in1 and s.in2 or s.in1)  # boolean
            s.flag3 /= s.in1.AO ^ s.in2.NZ ^ s.in1.Z ^ s.in2.P  # reduction

    TV_logic = [IO(), (0, 0, 0), (0xFF, 0, 0xFF), (0x34, 0x12, 0x46)]
    SV_logic = (
        "module ParamWidthLogic\n"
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
        "  assign __out = in1 + in2;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = in1 & in2;\n"
        "    b = in1 ^ __LP0 | __LP1 - in2 | in1;\n"
        "    c = (in1 << in2) + $signed($signed(in2) >>> in1);\n"
        "    d = in1 > in2 ? in1 : in2;\n"
        "    flag1 = ~(in1 != __LP1) & in2 != __LP1;\n"
        "    flag2 = in1 != __LP1 & in2 != __LP1 | in1 != __LP1;\n"
        "    flag3 = in1 == __LP0 ^ in2 != __LP1 ^ in1 == __LP1 ^ ^in2;\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_logic(self):
        self.simulate(self.ParamWidthLogic(), self.TV_logic)
        self.translate(self.ParamWidthLogic(), self.SV_logic)

    # Subscripted access for parameterized width signals
    #
    class ParamWidthSubscript(RawModule):
        WIDTH = ModuleParam(16)

        @build
        def build_all(s):
            s.in1 = Input(s.WIDTH)
            s.in2 = Input(s.WIDTH)
            s.out = Output(8)

            s.a = Logic(8)
            s.flag = Logic()

            s.out @= s.in1[:8] & s.in2[8:16]  # slice

        @comb
        def update(s):
            s.a /= s.in1[0, 8] ^ s.in2[s.WIDTH - 1, -8]  # part-select
            s.flag /= s.in1[0] | s.in2[s.WIDTH - 1]  # bit-select

    class IO_Subscript(IOStruct):
        in1 = Input(16)
        in2 = Input(16)
        out = Output(8)

    TV_subscript = [
        IO_Subscript(),
        (0, 0, 0),
        (0xFFFF, 0, 0),
        (0x34AB, 0xFFCD, 0xAB),
    ]
    SV_subscript = (
        "module ParamWidthSubscript\n"
        "  #(parameter WIDTH = 16) (\n"
        "  input  [WIDTH - 1:0] in1,\n"
        "                       in2,\n"
        "  output [7:0]         out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0] __out;\n"
        "\n"
        "  logic [7:0] a;\n"
        "  logic       flag;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in1[7:0] & in2[15:8];\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = in1[0 +: 8] ^ in2[WIDTH - 1 -: 8];\n"
        "    flag = in1[0] | in2[WIDTH - 1];\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_subscript(self):
        self.simulate(self.ParamWidthSubscript(), self.TV_subscript)
        self.translate(self.ParamWidthSubscript(), self.SV_subscript)

    # Parameterized width for array elements
    #
    class ParamWidthArray(Module):
        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.in1 = Input(s.WIDTH)
            s.in2 = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.array = Logic(s.WIDTH) @ 4

            s.out @= s.array[2]

        @seq
        def update_ff(s):
            s.array[0] <<= s.in1
            s.array[1] <<= s.in2
            s.array[2] <<= s.array[0] & s.array[1]
            s.array[3] <<= s.array[0] | s.array[1]

    TV_array = [
        IO(),
        (0, 0, None),
        (0xFF, 0xAB, 0),
        (0xCD, 0x0F, 0xAB),
        (0, 0, 0x0D),
    ]
    SV_array = (
        "module ParamWidthArray\n"
        "  #(parameter WIDTH = 8) (\n"
        "  input                clk,\n"
        "  input  [WIDTH - 1:0] in1,\n"
        "                       in2,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [WIDTH - 1:0] __out;\n"
        "\n"
        "  logic [WIDTH - 1:0] array[0:3];\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = array[2];\n"
        "\n"
        "  // @seq update_ff()\n"
        "  always @(posedge clk) begin\n"
        "    array[0] <= in1;\n"
        "    array[1] <= in2;\n"
        "    array[2] <= array[0] & array[1];\n"
        "    array[3] <= array[0] | array[1];\n"
        "  end // always @(posedge)\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_array(self):
        self.simulate(self.ParamWidthArray(), self.TV_array)
        self.translate(self.ParamWidthArray(), self.SV_array)


# Test inferred parameterized width for integer constants.
class TestParamWidthInt(BaseTestCase):
    class IO(IOStruct):
        in1 = Input(8)
        in2 = Input(8)
        out = Output(8)

    # Assignments from parameterized width integers
    #
    class ParamWidthIntAssign(RawModule):
        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.in1 = Input(s.WIDTH)
            s.in2 = Input(s.WIDTH)
            s.out = Output(s.WIDTH)

            s.a = Logic(s.WIDTH)

            s.out @= -123

        @comb
        def update(s):
            s.a /= 123

    TV_assign = [IO(), (0, 0, -123)]
    SV_assign = (
        "module ParamWidthIntAssign\n"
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
        "  localparam [WIDTH - 1:0] __LP0 = -123;\n"
        "  localparam [WIDTH - 1:0] __LP1 = 123;\n"
        "\n"
        "  logic      [WIDTH - 1:0] a;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = __LP0;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb\n"
        "    a = __LP1;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_int_assign(self):
        self.simulate(self.ParamWidthIntAssign(), self.TV_assign)
        self.translate(self.ParamWidthIntAssign(), self.SV_assign)

    # Operations containing parameterized width integers
    #
    class ParamWidthIntOps(RawModule):
        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.in1 = Input(s.WIDTH)
            s.in2 = Input(s.WIDTH)
            s.out = Output(s.WIDTH)

            s.a = Logic(s.WIDTH)
            s.b = Logic(s.WIDTH)
            s.c = Logic(s.WIDTH)
            s.d = Logic(s.WIDTH)
            s.flag1 = Logic()
            s.flag2 = Logic()

            s.out @= s.in1 + 1  # arithmetic, right int

        @comb
        def update(s):
            s.a /= 0xFF & s.in1  # bitwise, left int
            s.b /= (s.in1 << 1) + (s.in2.S >> 2)  # shift, int shamt
            s.c /= s.in1 if s.in2 else 0  # conditional, else int
            s.d /= 0 if s.in1 else s.in2  # conditional, then int
            s.flag1 /= Bool(s.in1 and 123 or s.in2)  # boolean
            s.flag2 /= 1 != s.in1 and s.in2.S > -123  # compare

    TV_ops = [IO(), (0, 0, 1), (0xFF, 0, 0), (0x34, 0, 0x35)]
    SV_ops = (
        "module ParamWidthIntOps\n"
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
        "  localparam [WIDTH - 1:0] __LP0 = 1;\n"
        "  localparam [WIDTH - 1:0] __LP1 = 255;\n"
        "  localparam [WIDTH - 1:0] __LP2 = 2;\n"
        "  localparam [WIDTH - 1:0] __LP3 = 0;\n"
        "  localparam [WIDTH - 1:0] __LP4 = -123;\n"
        "\n"
        "  logic      [WIDTH - 1:0] a;\n"
        "  logic      [WIDTH - 1:0] b;\n"
        "  logic      [WIDTH - 1:0] c;\n"
        "  logic      [WIDTH - 1:0] d;\n"
        "  logic                    flag1;\n"
        "  logic                    flag2;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in1 + __LP0;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = __LP1 & in1;\n"
        "    b = (in1 << __LP0) + $signed($signed(in2) >>> __LP2);\n"
        "    c = in2 != __LP3 ? in1 : __LP3;\n"
        "    d = in1 != __LP3 ? __LP3 : in2;\n"
        "    flag1 = in1 != __LP3 & (|(32'h7B)) | in2 != __LP3;\n"
        "    flag2 = __LP0 != in1 & $signed(in2) > $signed(__LP4);\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_int_ops(self):
        self.simulate(self.ParamWidthIntOps(), self.TV_ops)
        self.translate(self.ParamWidthIntOps(), self.SV_ops)


# Test parameterized width for module parameters.
class TestParamWidthMP(BaseTestCase):
    class IO8(IOStruct):
        in1 = Input(8)
        in2 = Input(8)
        out = Output(8)

    class IO16(IOStruct):
        in1 = Input(16)
        in2 = Input(16)
        out = Output(16)

    # Assignments from parameterized width module parameters
    #
    class ParamWidthMPAssign(RawModule):
        WIDTH = ModuleParam(8)
        VALUE = ModuleParam(Bits(WIDTH))

        @build
        def build_all(s):
            s.in1 = Input(s.WIDTH)
            s.in2 = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.tmp = Logic(s.WIDTH)

            s.out @= s.VALUE

        @comb
        def update(s):
            s.tmp /= s.VALUE

    TV_assign8 = [IO8(), (0, 0, 0x0F), (0xFF, 0, 0x0F)]
    TV_assign16 = [IO16(), (0, 0, 0x1234), (0xFFFF, 0, 0x1234)]
    SV_assign = (
        "module ParamWidthMPAssign\n"
        "  #(parameter               WIDTH = 8,\n"
        "    parameter [WIDTH - 1:0] VALUE) (\n"
        "  input  [WIDTH - 1:0] in1,\n"
        "                       in2,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [WIDTH - 1:0] __out;\n"
        "\n"
        "  logic [WIDTH - 1:0] tmp;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = VALUE;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb\n"
        "    tmp = VALUE;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_mp_assign(self):
        # Default width
        self.simulate(self.ParamWidthMPAssign(VALUE=b8(0x0F)), self.TV_assign8)
        self.translate(self.ParamWidthMPAssign(VALUE=b8(0x0F)), self.SV_assign)
        # WIDTH=16
        self.simulate(
            self.ParamWidthMPAssign(WIDTH=16, VALUE=b16(0x1234)),
            self.TV_assign16,
        )
        self.translate(
            self.ParamWidthMPAssign(WIDTH=16, VALUE=b16(0x1234)),
            self.SV_assign,
        )

    # Operations containing parameterized width module parameter
    #
    class ParamWidthMPOps(RawModule):
        WIDTH = ModuleParam(8)
        VALUE = ModuleParam(Bits(WIDTH))

        @build
        def build_all(s):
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

    TV_ops8 = [IO8(), (0, 0, 0x0F), (0xFF, 0, 0x0E), (0x34, 0x12, 0x43)]
    SV_ops = (
        "module ParamWidthMPOps\n"
        "  #(parameter               WIDTH = 8,\n"
        "    parameter [WIDTH - 1:0] VALUE) (\n"
        "  input  [WIDTH - 1:0] in1,\n"
        "                       in2,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [WIDTH - 1:0] __out;\n"
        "\n"
        "  // Local parameters\n"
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

    def test_param_width_mp_ops(self):
        self.simulate(self.ParamWidthMPOps(VALUE=b8(0x0F)), self.TV_ops8)
        self.translate(self.ParamWidthMPOps(VALUE=b8(0x0F)), self.SV_ops)

    # Operations containing parameterized width module parameter and integer
    #
    class ParamWidthMPOpInt(RawModule):
        WIDTH = ModuleParam(8)
        VALUE = ModuleParam(Bits(WIDTH))

        @build
        def build_all(s):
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

            s.out @= s.VALUE + 1  # arithmetic

        @comb
        def update(s):
            s.a /= 0xFF & s.VALUE  # bitwise
            s.b /= (s.VALUE << 1) + (s.VALUE.S >> 2)  # shift, int shamt
            s.c /= s.VALUE if s.in1 else 0  # conditional, else int
            s.d /= -1 if s.in1 else s.VALUE  # conditional, then int
            s.flag1 /= Bool(s.VALUE and 123 or s.VALUE)  # boolean
            s.flag2 /= 1 != s.VALUE and s.VALUE.S > -123  # compare

    TV_op_int8 = [IO8(), (0, 0, 0x10), (0xFF, 0, 0x10), (0x34, 0x12, 0x10)]
    SV_op_int = (
        "module ParamWidthMPOpInt\n"
        "  #(parameter               WIDTH = 8,\n"
        "    parameter [WIDTH - 1:0] VALUE) (\n"
        "  input  [WIDTH - 1:0] in1,\n"
        "                       in2,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [WIDTH - 1:0] __out;\n"
        "\n"
        "  // Local parameters\n"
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
        "  logic                    flag3;\n"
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

    def test_param_width_mp_op_int(self):
        self.simulate(self.ParamWidthMPOpInt(VALUE=b8(0x0F)), self.TV_op_int8)
        self.translate(self.ParamWidthMPOpInt(VALUE=b8(0x0F)), self.SV_op_int)

    # Parameterized width expression for module parameter
    #
    class ParamWidthExprMP(RawModule):
        WIDTH = ModuleParam(4)
        MASK = ModuleParam(Bits(WIDTH * 2))

        @build
        def build_all(s):
            s.in1 = Input(s.WIDTH * 2)
            s.in2 = Input(s.WIDTH * 2)
            s.out = Output(s.WIDTH * 2)
            s.a = Logic(s.WIDTH * 2)
            s.b = Logic(s.WIDTH * 2)
            s.c = Logic(s.WIDTH * 2)
            s.d = Logic(s.WIDTH * 2)
            s.flag1 = Logic()
            s.flag2 = Logic()
            s.flag3 = Logic()

            s.out @= s.in1 & s.MASK  # bitwise

        @comb
        def update(s):
            s.a /= s.MASK + s.in2  # arithmetic
            s.b /= ~s.MASK | -s.MASK | +s.MASK  # unary
            s.c /= (s.MASK << s.in1) + (s.in2.S >> (s.MASK & 0xF))  # shift
            s.d /= s.MASK if s.in1 > s.in2 else s.in1  # conditional
            s.flag1 /= (not s.MASK) & Bool(s.MASK)  # bool-bit
            s.flag2 /= Bool(s.MASK and s.in1 or s.MASK)  # boolean
            s.flag3 /= s.in1 != s.MASK and s.MASK.S > s.in2.S  # compare

    TV_expr_mp_w4 = [IO8(), (0, 0, 0), (0xFF, 0, 0x0F), (0x34, 0x12, 0x04)]
    TV_expr_mp_w8 = [
        IO16(),
        (0, 0, 0),
        (0xFFFF, 0, 0x00FF),
        (0x34AB, 0, 0x00AB),
    ]
    SV_expr_mp = (
        "module ParamWidthExprMP\n"
        "  #(parameter                   WIDTH = 4,\n"
        "    parameter [WIDTH * 2 - 1:0] MASK) (\n"
        "  input  [WIDTH * 2 - 1:0] in1,\n"
        "                           in2,\n"
        "  output [WIDTH * 2 - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [WIDTH * 2 - 1:0] __out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [WIDTH * 2 - 1:0] __LP0 = -1;\n"
        "  localparam [WIDTH * 2 - 1:0] __LP1 = 0;\n"
        "  localparam [WIDTH * 2 - 1:0] __LP2 = 15;\n"
        "\n"
        "  logic      [WIDTH * 2 - 1:0] a;\n"
        "  logic      [WIDTH * 2 - 1:0] b;\n"
        "  logic      [WIDTH * 2 - 1:0] c;\n"
        "  logic      [WIDTH * 2 - 1:0] d;\n"
        "  logic                        flag1;\n"
        "  logic                        flag2;\n"
        "  logic                        flag3;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in1 & MASK;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = MASK + in2;\n"
        "    b = MASK ^ __LP0 | __LP1 - MASK | MASK;\n"
        "    c = (MASK << in1) + $signed($signed(in2) >>> (MASK & __LP2));\n"
        "    d = in1 > in2 ? MASK : in1;\n"
        "    flag1 = ~(MASK != __LP1) & MASK != __LP1;\n"
        "    flag2 = MASK != __LP1 & in1 != __LP1 | MASK != __LP1;\n"
        "    flag3 = in1 != MASK & $signed(MASK) > $signed(in2);\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_expr_mp(self):
        # Default WIDTH=4, MASK=0x0F
        self.simulate(self.ParamWidthExprMP(MASK=b8(0x0F)), self.TV_expr_mp_w4)
        self.translate(self.ParamWidthExprMP(MASK=b8(0x0F)), self.SV_expr_mp)
        # WIDTH=8, MASK=0x00FF
        self.simulate(
            self.ParamWidthExprMP(WIDTH=8, MASK=b16(0x00FF)),
            self.TV_expr_mp_w8,
        )
        self.translate(
            self.ParamWidthExprMP(WIDTH=8, MASK=b16(0x00FF)), self.SV_expr_mp
        )

    # Specialize parameterized width from integer.
    #
    class SpecParamWidthMPFromInt(RawModule):
        class SubModule(RawModule):
            DW = ModuleParam(8)
            MASK = ModuleParam(Bits(DW))

            @build
            def build_all(s):
                s.in_ = Input(s.DW)
                s.out = Output(s.DW)
                s.out @= s.in_ & s.MASK

        @build
        def build_all(s):
            s.in1 = Input(16)
            s.in2 = Input(16)
            s.out = Output(16)
            s.submodule = s.SubModule(s.in1, s.out, DW=16, MASK=b16(0x0F))

    TV_spec_mp_from_int = [
        IO16(),
        (0, 0, 0),
        (0xFFFF, 0, 0x000F),
        (0x34AB, 0, 0x000B),
    ]
    SV_spec_mp_from_int = (
        "module SubModule\n"
        "  #(parameter            DW = 8,\n"
        "    parameter [DW - 1:0] MASK) (\n"
        "  input  [DW - 1:0] in_,\n"
        "  output [DW - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [DW - 1:0] __out;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in_ & MASK;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
        "\n"
        "module SpecParamWidthMPFromInt(\n"
        "  input  [15:0] in1,\n"
        "                in2,\n"
        "  output [15:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __out;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(s.in1, s.out, DW=16, MASK=b16(0x0F))\n"
        "  SubModule #(\n"
        "    .DW(16),\n"
        "    .MASK(15)\n"
        "  ) submodule (\n"
        "    .in_ (in1),\n"
        "    .out (__out)\n"
        "  );\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_spec_param_width_mp_from_int(self):
        self.simulate(self.SpecParamWidthMPFromInt(), self.TV_spec_mp_from_int)
        self.translate(
            self.SpecParamWidthMPFromInt(), self.SV_spec_mp_from_int
        )

    # Specialize parameterized width from module parameter.
    #
    class SpecParamWidthMPFromMP(RawModule):
        class SubModule(RawModule):
            DW = ModuleParam(8)
            MASK = ModuleParam(Bits(DW))

            @build
            def build_all(s):
                s.in_ = Input(s.DW)
                s.out = Output(s.DW)
                s.out @= s.in_ & s.MASK

        WIDTH = ModuleParam(16)

        @build
        def build_all(s):
            s.in1 = Input(s.WIDTH)
            s.in2 = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.submodule = s.SubModule(
                s.in1, s.out, DW=s.WIDTH, MASK=b16(0x00FF)
            )

    TV_spec_mp_from_mp = [
        IO16(),
        (0, 0, 0),
        (0xFFFF, 0, 0x00FF),
        (0x34AB, 0, 0x00AB),
    ]
    SV_spec_mp_from_mp = (
        "module SubModule\n"
        "  #(parameter            DW = 8,\n"
        "    parameter [DW - 1:0] MASK) (\n"
        "  input  [DW - 1:0] in_,\n"
        "  output [DW - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [DW - 1:0] __out;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in_ & MASK;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
        "\n"
        "module SpecParamWidthMPFromMP\n"
        "  #(parameter WIDTH = 16) (\n"
        "  input  [WIDTH - 1:0] in1,\n"
        "                       in2,\n"
        "  output [WIDTH - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [WIDTH - 1:0] __out;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(\n"
        "  SubModule #(\n"
        "    .DW(WIDTH),\n"
        "    .MASK(16'hFF)\n"
        "  ) submodule (\n"
        "    .in_ (in1),\n"
        "    .out (__out)\n"
        "  );\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_spec_param_width_mp_from_mp(self):
        self.simulate(self.SpecParamWidthMPFromMP(), self.TV_spec_mp_from_mp)
        self.translate(self.SpecParamWidthMPFromMP(), self.SV_spec_mp_from_mp)

    # Specialize parameterized width from parameter expression.
    #
    class SpecParamWidthMPFromExpr(RawModule):
        class SubModule(RawModule):
            DW = ModuleParam(8)
            MASK = ModuleParam(Bits(DW))

            @build
            def build_all(s):
                s.in_ = Input(s.DW)
                s.out = Output(s.DW)
                s.out @= s.in_ & s.MASK

        WIDTH = ModuleParam(8)

        @build
        def build_all(s):
            s.in1 = Input(s.WIDTH * 2)
            s.in2 = Input(s.WIDTH * 2)
            s.out = Output(s.WIDTH * 2)
            s.submodule = s.SubModule(
                s.in1, s.out, DW=s.WIDTH * 2, MASK=b16(0xFF00)
            )

    TV_spec_mp_from_expr = [
        IO16(),
        (0, 0, 0),
        (0xFFFF, 0, 0xFF00),
        (0x34AB, 0, 0x3400),
    ]
    SV_spec_mp_from_expr = (
        "module SubModule\n"
        "  #(parameter            DW = 8,\n"
        "    parameter [DW - 1:0] MASK) (\n"
        "  input  [DW - 1:0] in_,\n"
        "  output [DW - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [DW - 1:0] __out;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in_ & MASK;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
        "\n"
        "module SpecParamWidthMPFromExpr\n"
        "  #(parameter WIDTH = 8) (\n"
        "  input  [WIDTH * 2 - 1:0] in1,\n"
        "                           in2,\n"
        "  output [WIDTH * 2 - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [WIDTH * 2 - 1:0] __out;\n"
        "\n"
        "  // SubModule submodule\n"
        "  // s.submodule = s.SubModule(\n"
        "  SubModule #(\n"
        "    .DW(WIDTH * 2),\n"
        "    .MASK(16'hFF00)\n"
        "  ) submodule (\n"
        "    .in_ (in1),\n"
        "    .out (__out)\n"
        "  );\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_spec_param_width_mp_from_expr(self):
        self.simulate(
            self.SpecParamWidthMPFromExpr(), self.TV_spec_mp_from_expr
        )
        self.translate(
            self.SpecParamWidthMPFromExpr(), self.SV_spec_mp_from_expr
        )
