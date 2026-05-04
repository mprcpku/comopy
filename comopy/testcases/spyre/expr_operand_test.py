# Tests for SPYRE expression: operands
#

import pytest

from comopy import *
from comopy.bits import b8


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(ir_config=IRConfig.debug()):
        yield


class TestAttr(BaseTestCase):
    class Attr(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(8)
            s.out = Output(8)

    class IO(IOStruct):
        in_ = Input(8)
        out = Output(8)

    class InOutPorts(Attr):
        @comb
        def update(self):
            self.out /= self.in_

    TV_ports = [IO(), (0xAB, 0xAB)]
    SV_ports = "  // @comb update()\n  always_comb\n    __out = in_;\n\n"

    def test_ports(self):
        self.simulate(self.InOutPorts(), self.TV_ports)
        self.translate(self.InOutPorts(), self.SV_ports)

    class LogicAttr(Attr):
        @build
        def build_logic(s):
            s.temp = Logic(8)

        @comb
        def update(self):
            self.temp /= self.in_
            self.out /= self.temp

    TV_logic = [IO(), (0xAB, 0xAB)]
    SV_logic = (
        "  logic [7:0] temp;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    temp = in_;\n"
        "    __out = temp;\n"
        "  end // always_comb\n"
        "\n"
    )

    def test_logic(self):
        self.simulate(self.LogicAttr(), self.TV_logic)
        self.translate(self.LogicAttr(), self.SV_logic)


CONST_INT = 123
CONST_NEG = -123
CONST_WIDTH = 16
CONST_BITS = b8(0x80)


# Test the local parameter (forced i32) for a global integer value.
class TestGlobalInt(BaseTestCase):
    class GlobalConst(RawModule):
        @build
        def ports(s):
            s.out1 = Output(16)
            s.out2 = Output(16)

    class IO(IOStruct):
        out1 = Output(16)
        out2 = Output(16)

    # Forced i32 local parameter in connection assignment
    #
    class ConnI32(GlobalConst):
        @build
        def assign(s):
            s.out1 @= CONST_INT
            s.out2 @= CONST_INT

    TV_conn_i32 = [IO(), (123, 123)]
    SV_conn_i32 = (
        "  // Local parameters\n"
        "  localparam [31:0] CONST_INT = 123;\n"
        "\n"
        "  // @build assign()\n"
        "  assign __out1 = CONST_INT;\n"
        "  assign __out2 = CONST_INT;\n"
    )

    def test_conn_i32(self):
        self.simulate(self.ConnI32(), self.TV_conn_i32)
        self.translate(self.ConnI32(), self.SV_conn_i32)

    # Forced i32 local parameter with negative value in connection assignment
    #
    class ConnSI32(GlobalConst):
        @build
        def assign(s):
            s.out1 @= CONST_NEG
            s.out2 @= CONST_NEG

    TV_conn_si32 = [IO(), (-123, -123)]
    SV_conn_si32 = (
        "  // Local parameters\n"
        "  localparam [31:0] CONST_NEG = -123;\n"
        "\n"
        "  // @build assign()\n"
        "  assign __out1 = CONST_NEG;\n"
        "  assign __out2 = CONST_NEG;\n"
    )

    def test_conn_si32(self):
        self.simulate(self.ConnSI32(), self.TV_conn_si32)
        self.translate(self.ConnSI32(), self.SV_conn_si32)

    # Expression with forced i32 local parameter in connection assignment
    #
    class ConnI32Expr(GlobalConst):
        @build
        def assign(s):
            s.out1 @= CONST_INT + 1
            s.out2 @= CONST_INT - 1

    TV_conn_i32_expr = [IO(), (124, 122)]
    SV_conn_i32_expr = (
        "  // Local parameters\n"
        "  localparam [31:0] CONST_INT = 123;\n"
        "\n"
        "  // @build assign()\n"
        "  assign __out1 = CONST_INT + 32'h1;\n"
        "  assign __out2 = CONST_INT - 32'h1;\n"
    )

    def test_conn_i32_expr(self):
        self.simulate(self.ConnI32Expr(), self.TV_conn_i32_expr)
        self.translate(self.ConnI32Expr(), self.SV_conn_i32_expr)

    # Forced i32 local parameter in @comb block
    #
    class CombI32(GlobalConst):
        @comb
        def update(s):
            s.out1 /= CONST_INT
            s.out2 /= CONST_INT

    TV_comb_i32 = [IO(), (123, 123)]
    SV_comb_i32 = (
        "  // Local parameters\n"
        "  localparam [31:0] CONST_INT = 123;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __out1 = CONST_INT;\n"
        "    __out2 = CONST_INT;\n"
        "  end // always_comb\n"
    )

    def test_comb_i32(self):
        self.simulate(self.CombI32(), self.TV_comb_i32)
        self.translate(self.CombI32(), self.SV_comb_i32)

    # Forced i32 local parameter with negative value in @comb block
    #
    class CombSI32(GlobalConst):
        @comb
        def update(s):
            s.out1 /= CONST_NEG
            s.out2 /= CONST_NEG

    TV_comb_si32 = [IO(), (-123, -123)]
    SV_comb_si32 = (
        "  // Local parameters\n"
        "  localparam [31:0] CONST_NEG = -123;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __out1 = CONST_NEG;\n"
        "    __out2 = CONST_NEG;\n"
        "  end // always_comb\n"
    )

    def test_comb_si32(self):
        self.simulate(self.CombSI32(), self.TV_comb_si32)
        self.translate(self.CombSI32(), self.SV_comb_si32)

    # Expression with forced i32 local parameter in @comb block
    #
    class CombI32Expr(GlobalConst):
        @comb
        def update(s):
            s.out1 /= CONST_INT + 1
            s.out2 /= CONST_INT - 1

    TV_comb_i32_expr = [IO(), (124, 122)]
    SV_comb_i32_expr = (
        "  // Local parameters\n"
        "  localparam [31:0] CONST_INT = 123;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __out1 = CONST_INT + 32'h1;\n"
        "    __out2 = CONST_INT - 32'h1;\n"
        "  end // always_comb\n"
    )

    def test_comb_i32_expr(self):
        self.simulate(self.CombI32Expr(), self.TV_comb_i32_expr)
        self.translate(self.CombI32Expr(), self.SV_comb_i32_expr)

    # Expression with forced i32 local parameter in subscripts
    #
    class I32ExprIndex(GlobalConst):
        @comb
        def update(s):
            s.out1 /= 0
            s.out2 /= 0
            s.out1[CONST_WIDTH - 1, -8] /= 0xAB
            s.out2[: (CONST_WIDTH - 12) << 1] /= 0x12

    TV_i32_expr_index = [IO(), (0xAB00, 0x0012)]
    SV_i32_expr_index = (
        "  // Local parameters\n"
        "  localparam [31:0] CONST_WIDTH = 16;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __out1 = 16'h0;\n"
        "    __out2 = 16'h0;\n"
        "    __out1[CONST_WIDTH - 1 -: 8] = 8'hAB;\n"
        "    __out2[(CONST_WIDTH - 12 << 1) - 1 : 0] = 8'h12;\n"
        "  end // always_comb\n"
    )

    def test_i32_expr_index(self):
        self.simulate(self.I32ExprIndex(), self.TV_i32_expr_index)
        self.translate(self.I32ExprIndex(), self.SV_i32_expr_index)

    # Shift expression with forced i32 local parameter in subscripts
    # - Keep constant when aligning shift amount width.
    # - Arithmetic right shift for forced i32 expression.
    #
    class I32ShiftIndex(GlobalConst):
        @comb
        def update(s):
            s.out1 /= 0
            s.out2 /= 0
            s.out1[CONST_WIDTH - 1, -8] /= 0xAB
            s.out2[: CONST_WIDTH >> ((CONST_BITS ^ CONST_BITS) + 1)] /= 0x12

    TV_i32_shift_index = [IO(), (0xAB00, 0x0012)]
    SV_i32_shift_index = (
        "  // Local parameters\n"
        "  localparam [31:0] CONST_WIDTH = 16;\n"
        "  localparam [7:0]  CONST_BITS = 128;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __out1 = 16'h0;\n"
        "    __out2 = 16'h0;\n"
        "    __out1[CONST_WIDTH - 1 -: 8] = 8'hAB;\n"
        "    __out2[$signed($signed(CONST_WIDTH) >>> "
        "(CONST_BITS ^ CONST_BITS) + 8'h1) - 1 : 0] = 8'h12;\n"
        "  end // always_comb\n"
    )

    def test_i32_shift_index(self):
        self.simulate(self.I32ShiftIndex(), self.TV_i32_shift_index)
        self.translate(self.I32ShiftIndex(), self.SV_i32_shift_index)


# Test the local parameter for a global Bits value.
class TestGlobalBits(BaseTestCase):
    class GlobalConst(RawModule):
        @build
        def ports(s):
            s.out1 = Output(16)
            s.out2 = Output(16)

    class IO(IOStruct):
        out1 = Output(16)
        out2 = Output(16)

    class ConnBitsExpr(GlobalConst):
        @build
        def assign(s):
            s.out1 @= cat(b8(0), CONST_BITS)
            s.out2 @= cat(CONST_BITS, b8(0))

    TV_conn_bits_expr = [IO(), (0x80, 0x8000)]
    SV_conn_bits_expr = (
        "  // Variables for output ports\n"
        "  logic      [15:0] __out1;\n"
        "  logic      [15:0] __out2;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [7:0]  CONST_BITS = 128;\n"
        "\n"
        "  // @build assign()\n"
        "  assign __out1 = {8'h0, CONST_BITS};\n"
        "  assign __out2 = {CONST_BITS, 8'h0};\n"
    )

    def test_conn_bits_expr(self):
        self.simulate(self.ConnBitsExpr(), self.TV_conn_bits_expr)
        self.translate(self.ConnBitsExpr(), self.SV_conn_bits_expr)


class TestModuleParamInt(BaseTestCase):
    class ModuleParamInt(RawModule):
        @build
        def build_all(s):
            s.out1 = Output(16)
            s.out2 = Output(16)

    class IO(IOStruct):
        out1 = Output(16)
        out2 = Output(16)

    # Integer module parameter in connection assignment
    #
    class ConnMPInt(ModuleParamInt):
        VALUE = ModuleParam(123)

        @build
        def assign(s):
            s.out1 @= s.VALUE
            s.out2 @= s.VALUE

    TV_conn_mp_int = [IO(), (123, 123)]
    SV_conn_mp_int = (
        "  // Variables for output ports\n"
        "  logic [15:0] __out1;\n"
        "  logic [15:0] __out2;\n"
        "\n"
        "  // @build assign()\n"
        "  assign __out1 = VALUE;\n"
        "  assign __out2 = VALUE;\n"
    )

    def test_conn_mp_int(self):
        self.simulate(self.ConnMPInt(), self.TV_conn_mp_int)
        self.translate(self.ConnMPInt(), self.SV_conn_mp_int)

    # Expression with module parameter in connection assignment
    #
    class ConnMPIntExpr(ModuleParamInt):
        VALUE = ModuleParam(123)

        @build
        def assign(s):
            s.out1 @= s.VALUE + 1
            s.out2 @= s.VALUE - 1

    TV_conn_mp_int_expr = [IO(), (124, 122)]
    SV_conn_mp_int_expr = (
        "  // Variables for output ports\n"
        "  logic [15:0] __out1;\n"
        "  logic [15:0] __out2;\n"
        "\n"
        "  // @build assign()\n"
        "  assign __out1 = VALUE + 32'h1;\n"
        "  assign __out2 = VALUE - 32'h1;\n"
    )

    def test_conn_mp_int_expr(self):
        self.simulate(self.ConnMPIntExpr(), self.TV_conn_mp_int_expr)
        self.translate(self.ConnMPIntExpr(), self.SV_conn_mp_int_expr)

    # Module parameter in @comb block
    #
    class CombMPInt(ModuleParamInt):
        VALUE = ModuleParam(123)

        @comb
        def update(s):
            s.out1 /= s.VALUE
            s.out2 /= s.VALUE

    TV_comb_mp_int = [IO(), (123, 123)]
    SV_comb_mp_int = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __out1 = VALUE;\n"
        "    __out2 = VALUE;\n"
        "  end // always_comb\n"
    )

    def test_comb_mp_int(self):
        self.simulate(self.CombMPInt(), self.TV_comb_mp_int)
        self.translate(self.CombMPInt(), self.SV_comb_mp_int)

    # Expression with module parameter in @comb block
    #
    class CombMPIntExpr(ModuleParamInt):
        VALUE = ModuleParam(123)

        @comb
        def update(s):
            s.out1 /= s.VALUE + 1
            s.out2 /= s.VALUE - 1

    TV_comb_mp_int_expr = [IO(), (124, 122)]
    SV_comb_mp_int_expr = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __out1 = VALUE + 32'h1;\n"
        "    __out2 = VALUE - 32'h1;\n"
        "  end // always_comb\n"
    )

    def test_comb_mp_int_expr(self):
        self.simulate(self.CombMPIntExpr(), self.TV_comb_mp_int_expr)
        self.translate(self.CombMPIntExpr(), self.SV_comb_mp_int_expr)

    # Expression with module parameter in subscripts
    #
    class MPIntExprIndex(ModuleParamInt):
        WIDTH = ModuleParam(16)

        @comb
        def update(s):
            s.out1 /= 0
            s.out2 /= 0
            s.out1[s.WIDTH - 1, -8] /= 0xAB
            s.out2[(s.WIDTH >> 1) - 1, -8] /= 0x12

    TV_mp_int_expr_index = [IO(), (0xAB00, 0x0012)]
    SV_mp_int_expr_index = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __out1 = 16'h0;\n"
        "    __out2 = 16'h0;\n"
        "    __out1[WIDTH - 1 -: 8] = 8'hAB;\n"
        "    __out2[$signed($signed(WIDTH) >>> 1) - 1 -: 8] = 8'h12;\n"
        "  end // always_comb\n"
    )

    def test_mp_int_expr_index(self):
        self.simulate(self.MPIntExprIndex(), self.TV_mp_int_expr_index)
        self.translate(self.MPIntExprIndex(), self.SV_mp_int_expr_index)
