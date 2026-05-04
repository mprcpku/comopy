# Tests for SPYRE statement: for
#

import pytest

from comopy import *
from comopy.bits import b2


# Enable all debugging configurations.
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(ir_config=IRConfig.debug()):
        yield


# Test range() in for statement.
class TestRange(BaseTestCase):
    class Loop(RawModule):
        @build
        def ports(s):
            s.data = Input(32)
            s.result = Output(32)

    class IO(IOStruct):
        data = Input(32)
        result = Output(32)

    # range(count)
    #
    class RangeCount(Loop):
        @comb
        def update(s):
            for i in range(32):
                s.result[i] /= s.data[i]

    TV_range_count = [IO(), (0x12345678, 0x12345678)]
    SV_range_count = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 32; i += 1) begin\n"
        "      __result[i] = data[i];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_range_count(self):
        self.simulate(self.RangeCount(), self.TV_range_count)
        self.translate(self.RangeCount(), self.SV_range_count)

    # range(start, stop)
    #
    class RangeStartStop(Loop):
        @comb
        def update(s):
            for i in range(16, 32):
                s.result[i] /= s.data[i]
            for j in range(0, 16):
                s.result[j] /= s.data[16 - j - 1]

    TV_range_start_stop = [IO(), (0x12345555, 0x1234AAAA)]
    SV_range_start_stop = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 16; i < 32; i += 1) begin\n"
        "      __result[i] = data[i];\n"
        "    end\n"
        "    for (logic [31:0] j = 0; j < 16; j += 1) begin\n"
        "      __result[j] = data[16 - j - 1];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_range_start_stop(self):
        self.simulate(self.RangeStartStop(), self.TV_range_start_stop)
        self.translate(self.RangeStartStop(), self.SV_range_start_stop)

    # range(start, stop, step)
    #
    class RangeStep(Loop):
        @comb
        def update(s):
            for i in range(0, 32, 2):
                s.result[i, 2] /= s.data[i, 2]

    TV_range_step = [IO(), (0x12345678, 0x12345678)]
    SV_range_step = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 32; i += 2) begin\n"
        "      __result[i +: 2] = data[i +: 2];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_range_step(self):
        self.simulate(self.RangeStep(), self.TV_range_step)
        self.translate(self.RangeStep(), self.SV_range_step)

    # range($bits()), ForcedI32Type.FUNCTION_RET
    #
    class PopCount(Loop):
        @comb
        def update(s):
            s.result /= 0
            for i in range(s.data.W):
                if s.data[i]:
                    s.result /= s.result + 1

    TV_pop_count = [IO(), (0x0, 0), (0xFFFFFFFF, 32), (0xF0F0FF00, 16)]
    SV_pop_count = (
        "  // @comb update()\n"
        "  reg   [31:0] _GEN;\n"
        "  always_comb begin\n"
        "    __result = 32'h0;\n"
        "    _GEN = $bits(data);\n"
        "    for (logic [31:0] i = 0; i < _GEN; i += 1) begin\n"
        "      if (data[i])\n"
        "        __result = __result + 32'h1;\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_pop_count(self):
        self.simulate(self.PopCount(), self.TV_pop_count)
        self.translate(self.PopCount(), self.SV_pop_count)


# Test range() with module parameter in for statement.
class TestModuleParamRange(BaseTestCase):
    class Loop(RawModule):
        @build
        def ports(s):
            s.data = Input(32)
            s.result = Output(32)

    class IO(IOStruct):
        data = Input(32)
        result = Output(32)

    # Module parameter count
    #
    class MPRangeCount(Loop):
        N = ModuleParam(32)

        @comb
        def update(s):
            for i in range(s.N):
                s.result[i] /= s.data[i]

    TV_mp_range_count = [IO(), (0x12345678, 0x12345678)]
    TV_mp_range_count_n16 = [IO(), (0x12345678, 0x5678)]
    SV_mp_range_count = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < N; i += 1) begin\n"
        "      __result[i] = data[i];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_mp_range_count(self):
        self.simulate(self.MPRangeCount(), self.TV_mp_range_count)
        self.simulate(self.MPRangeCount(N=16), self.TV_mp_range_count_n16)
        self.translate(self.MPRangeCount(), self.SV_mp_range_count)

    # Module parameter start & stop
    #
    class MPRangeStartStop(Loop):
        N = ModuleParam(32)

        @comb
        def update(s):
            for i in range(s.N - 8, s.N):
                s.result[i] /= s.data[i]

    TV_mp_range_start_stop = [IO(), (0x12345678, 0x12000000)]
    TV_mp_range_start_stop_n16 = [IO(), (0x12345678, 0x00005600)]
    SV_mp_range_start_stop = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = N - 8; i < N; i += 1) begin\n"
        "      __result[i] = data[i];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_mp_range_start_stop(self):
        self.simulate(self.MPRangeStartStop(), self.TV_mp_range_start_stop)
        self.simulate(
            self.MPRangeStartStop(N=16), self.TV_mp_range_start_stop_n16
        )
        self.translate(self.MPRangeStartStop(), self.SV_mp_range_start_stop)

    # Module parameter start, stop & step
    #
    class MPRangeStep(Loop):
        N = ModuleParam(32)

        @comb
        def update(s):
            for i in range(s.N - 16, s.N, s.N >> 4):
                s.result[i] /= s.data[i]

    TV_mp_range_step = [IO(), (0xFFFFFFFF, 0x55550000)]
    TV_mp_range_step_n16 = [IO(), (0xFFFFFFFF, 0x0000FFFF)]
    SV_mp_range_step = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = N - 16; i < N; "
        "i += $signed($signed(N) >>> 4)) begin\n"
        "      __result[i] = data[i];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_mp_range_step(self):
        self.simulate(self.MPRangeStep(), self.TV_mp_range_step)
        self.simulate(self.MPRangeStep(N=16), self.TV_mp_range_step_n16)
        self.translate(self.MPRangeStep(), self.SV_mp_range_step)


# Test range() with local parameter in for statement.
class TestLocalParamRange(BaseTestCase):
    class Loop(RawModule):
        @build
        def ports(s):
            s.data = Input(32)
            s.result = Output(32)

    class IO(IOStruct):
        data = Input(32)
        result = Output(32)

    # Local parameter count
    #
    class LPRangeCount(Loop):
        @build
        def params(s):
            s.N = LocalParam(32)

        @comb
        def update(s):
            for i in range(s.N):
                s.result[i] /= s.data[i]

    TV_lp_range_count = [IO(), (0x12345678, 0x12345678)]
    SV_lp_range_count = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < N; i += 1) begin\n"
        "      __result[i] = data[i];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_lp_range_count(self):
        self.simulate(self.LPRangeCount(), self.TV_lp_range_count)
        self.translate(self.LPRangeCount(), self.SV_lp_range_count)

    # Local parameter start & stop
    #
    class LPRangeStartStop(Loop):
        @build
        def params(s):
            s.N = LocalParam(32)

        @comb
        def update(s):
            for i in range(s.N - 8, s.N):
                s.result[i] /= s.data[i]

    TV_lp_range_start_stop = [IO(), (0x12345678, 0x12000000)]
    SV_lp_range_start_stop = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = N - 8; i < N; i += 1) begin\n"
        "      __result[i] = data[i];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_lp_range_start_stop(self):
        self.simulate(self.LPRangeStartStop(), self.TV_lp_range_start_stop)
        self.translate(self.LPRangeStartStop(), self.SV_lp_range_start_stop)

    # Local parameter start, stop & step
    #
    class LPRangeStep(Loop):
        @build
        def params(s):
            s.N = LocalParam(32)

        @comb
        def update(s):
            for i in range(s.N - 16, s.N, s.N >> 4):
                s.result[i] /= s.data[i]

    TV_lp_range_step = [IO(), (0xFFFFFFFF, 0x55550000)]
    SV_lp_range_step = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = N - 16; i < N; "
        "i += $signed($signed(N) >>> 4)) begin\n"
        "      __result[i] = data[i];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_lp_range_step(self):
        self.simulate(self.LPRangeStep(), self.TV_lp_range_step)
        self.translate(self.LPRangeStep(), self.SV_lp_range_step)


# Test loop variable in for statement.
class TestLoopVar(BaseTestCase):
    class Loop(RawModule):
        @build
        def ports(s):
            s.data = Input(8)
            s.result = Output(8)

    class IO(IOStruct):
        data = Input(8)
        result = Output(8)

    # = forced_i32
    #
    class I32VarAssign(Loop):
        @comb
        def update(s):
            for i in range(4):
                s.result[i * 2, 2] /= i

    TV_i32_var_assign = [IO(), (0, 0b11100100)]
    SV_i32_var_assign = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 4; i += 1) begin\n"
        "      __result[i * 2 +: 2] = i;\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_assign(self):
        self.simulate(self.I32VarAssign(), self.TV_i32_var_assign)
        self.translate(self.I32VarAssign(), self.SV_i32_var_assign)

    # UnaryOp forced_i32
    #
    class I32VarUnary(Loop):
        @comb
        def update(s):
            s.result /= 0
            for i in range(1, 2):
                s.result[i, -2] /= ~i
                s.result[1 + i] /= not i
                s.result[2 + i] /= Bool(i)
                s.result[4 + i, -2] /= +i
                s.result[6 + i, -2] /= -i

    TV_i32_var_unary = [IO(), (None, 0b11011010)]
    SV_i32_var_unary = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __result = 8'h0;\n"
        "    for (logic [31:0] i = 1; i < 2; i += 1) begin\n"
        "      __result[i -: 2] = ~i;\n"
        "      __result[1 + i] = ~(|i);\n"
        "      __result[2 + i] = |i;\n"
        "      __result[4 + i -: 2] = i;\n"
        "      __result[6 + i -: 2] = 0 - i;\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_unary(self):
        self.simulate(self.I32VarUnary(), self.TV_i32_var_unary)
        self.translate(self.I32VarUnary(), self.SV_i32_var_unary)

    # forced_i32 + ...
    #
    class I32VarLeft(Loop):
        @comb
        def update(s):
            s.result /= s.data
            for i in range(5):
                s.result /= i + s.result

    TV_i32_var_left = [IO(), (100, 110)]
    SV_i32_var_left = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __result = data;\n"
        "    for (logic [31:0] i = 0; i < 5; i += 1) begin\n"
        "      __result = i[7:0] + __result;\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_left(self):
        self.simulate(self.I32VarLeft(), self.TV_i32_var_left)
        self.translate(self.I32VarLeft(), self.SV_i32_var_left)

    # ... + forced_i32
    #
    class I32VarRight(Loop):
        @comb
        def update(s):
            s.result /= s.data
            for i in range(5):
                s.result /= s.result + i

    TV_i32_var_right = [IO(), (100, 110)]
    SV_i32_var_right = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __result = data;\n"
        "    for (logic [31:0] i = 0; i < 5; i += 1) begin\n"
        "      __result = __result + i[7:0];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_right(self):
        self.simulate(self.I32VarRight(), self.TV_i32_var_right)
        self.translate(self.I32VarRight(), self.SV_i32_var_right)

    # ... << forced_i32
    #
    class I32VarShamt(Loop):
        @comb
        def update(s):
            s.result /= 0
            for i in range(8):
                s.result /= s.result | (s.data[i].ext(8) << i)

    TV_i32_var_shamt = [IO(), (0xAB, 0xAB)]
    SV_i32_var_shamt = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __result = 8'h0;\n"
        "    for (logic [31:0] i = 0; i < 8; i += 1) begin\n"
        "      __result = __result | {7'h0, data[i]} << i[7:0];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_shamt(self):
        self.simulate(self.I32VarShamt(), self.TV_i32_var_shamt)
        self.translate(self.I32VarShamt(), self.SV_i32_var_shamt)

    # forced_i32 >> ...
    #
    class I32VarRShift(Loop):
        @comb
        def update(s):
            s.result /= 0
            for i in range(1, 5):
                s.result /= s.result + (i >> 1)

    TV_i32_var_rshift = [IO(), (None, 4)]
    SV_i32_var_rshift = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __result = 8'h0;\n"
        "    for (logic [31:0] i = 1; i < 5; i += 1) begin\n"
        "      __result = __result + $signed($signed(i) >>> 1)[7:0];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_rshift(self):
        self.simulate(self.I32VarRShift(), self.TV_i32_var_rshift)
        self.translate(self.I32VarRShift(), self.SV_i32_var_rshift)

    # forced_i32 in ?:
    #
    class I32VarCond(Loop):
        @build
        def condition(s):
            s.rev = Logic()
            s.rev @= s.data[7]

        @comb
        def update(s):
            for i in range(2):
                # condition ? forced_i32 : forced_i32
                s.result[i * 2, 2] /= i if s.rev else 3 - i
            for j in range(1):
                # condition ? forced_i32 : constant
                s.result[4 + j * 2, 2] /= j if s.rev else b2(3)
                # condition ? constant : forced_i32
                s.result[6 + j * 2, 2] /= b2(3) if s.rev else j

    TV_i32_var_cond = [
        IO(),
        (0b10101010, 0b11000100),
        (0b01010101, 0b00111011),
    ]
    SV_i32_var_cond = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 2; i += 1) begin\n"
        "      __result[i * 2 +: 2] = rev ? i : 3 - i;\n"
        "    end\n"
        "    for (logic [31:0] j = 0; j < 1; j += 1) begin\n"
        "      __result[4 + j * 2 +: 2] = rev ? j[1:0] : 2'h3;\n"
        "      __result[6 + j * 2 +: 2] = rev ? 2'h3 : j[1:0];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_cond(self):
        self.simulate(self.I32VarCond(), self.TV_i32_var_cond)
        self.translate(self.I32VarCond(), self.SV_i32_var_cond)

    # forced_i32 >= ...; ... != forced_i32
    #
    class I32VarCompare(Loop):
        @comb
        def update(s):
            s.result /= 0
            for i in range(8):
                if i >= s.data:
                    s.result[i] /= 1
            for j in range(8):
                if s.data != j:
                    s.result[j] /= ~s.result[j]

    TV_i32_var_compare = [
        IO(),
        (4, 0b00011111),
        (0, 0b00000001),
        (8, 0b11111111),
    ]
    SV_i32_var_compare = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __result = 8'h0;\n"
        "    for (logic [31:0] i = 0; i < 8; i += 1) begin\n"
        "      if (i[7:0] >= data) begin\n"
        "        __result[i] = 1'h1;\n"
        "      end\n"
        "    end\n"
        "    for (logic [31:0] j = 0; j < 8; j += 1) begin\n"
        "      if (data != j[7:0]) begin\n"
        "        __result[j] = ~__result[j];\n"
        "      end\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_compare(self):
        self.simulate(self.I32VarCompare(), self.TV_i32_var_compare)
        self.translate(self.I32VarCompare(), self.SV_i32_var_compare)


# Test loop variable used as index.
class TestLoopVarIndex(BaseTestCase):
    class Loop(RawModule):
        @build
        def ports(s):
            s.data = Input(32)
            s.result = Output(32)

    class IO(IOStruct):
        data = Input(32)
        result = Output(32)

    # [forced_i32]
    #
    class I32VarIndex(Loop):
        @comb
        def update(s):
            for i in range(32):
                s.result[i] /= s.data[i]

    TV_i32_var_index = [IO(), (0x12345678, 0x12345678)]
    SV_i32_var_index = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 32; i += 1) begin\n"
        "      __result[i] = data[i];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_index(self):
        self.simulate(self.I32VarIndex(), self.TV_i32_var_index)
        self.translate(self.I32VarIndex(), self.SV_i32_var_index)

    # [constant - forced_i32 - constant]
    #
    class I32VarIndexSub(Loop):
        @comb
        def update(s):
            for i in range(32):
                s.result[i] /= s.data[32 - i - 1]

    TV_i32_var_index_sub = [IO(), (0x55555555, 0xAAAAAAAA)]
    SV_i32_var_index_sub = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 32; i += 1) begin\n"
        "      __result[i] = data[32 - i - 1];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_index_sub(self):
        self.simulate(self.I32VarIndexSub(), self.TV_i32_var_index_sub)
        self.translate(self.I32VarIndexSub(), self.SV_i32_var_index_sub)

    # [forced_i32 + forced_i32 ...]
    #
    class I32VarIndexAdd(Loop):
        @comb
        def update(s):
            for i in range(8):
                s.result[0 + i + i + i + i] /= s.data[28 - (i + i + i + i) + 0]
                s.result[1 + i + i + i + i] /= s.data[28 - (i + i + i + i) + 1]
                s.result[2 + i + i + i + i] /= s.data[28 - (i + i + i + i) + 2]
                s.result[3 + i + i + i + i] /= s.data[28 - (i + i + i + i) + 3]

    TV_i32_var_index_add = [IO(), (0x12345678, 0x87654321)]
    SV_i32_var_index_add = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 8; i += 1) begin\n"
        "      __result[0 + i + i + i + i] =\n"
        "        data[28 - (i + i + i + i) + 0];\n"
        "      __result[1 + i + i + i + i] =\n"
        "        data[28 - (i + i + i + i) + 1];\n"
        "      __result[2 + i + i + i + i] =\n"
        "        data[28 - (i + i + i + i) + 2];\n"
        "      __result[3 + i + i + i + i] =\n"
        "        data[28 - (i + i + i + i) + 3];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_index_add(self):
        self.simulate(self.I32VarIndexAdd(), self.TV_i32_var_index_add)
        self.translate(self.I32VarIndexAdd(), self.SV_i32_var_index_add)

    # [forced_i32 * constant ...]
    #
    class I32VarIndexMul(Loop):
        @comb
        def update(s):
            for i in range(8):
                s.result[0 + i * 4] /= s.data[28 - i * 4 + 0]
                s.result[1 + i * 4] /= s.data[28 - i * 4 + 1]
                s.result[2 + i * 4] /= s.data[28 - i * 4 + 2]
                s.result[3 + i * 4] /= s.data[28 - i * 4 + 3]

    TV_i32_var_index_mul = [IO(), (0x12345678, 0x87654321)]
    SV_i32_var_index_mul = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 8; i += 1) begin\n"
        "      __result[0 + i * 4] = data[28 - i * 4 + 0];\n"
        "      __result[1 + i * 4] = data[28 - i * 4 + 1];\n"
        "      __result[2 + i * 4] = data[28 - i * 4 + 2];\n"
        "      __result[3 + i * 4] = data[28 - i * 4 + 3];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_index_mul(self):
        self.simulate(self.I32VarIndexMul(), self.TV_i32_var_index_mul)
        self.translate(self.I32VarIndexMul(), self.SV_i32_var_index_mul)

    # [-forced_i32 ...]
    #
    class I32VarIndexNeg(Loop):
        @comb
        def update(s):
            for i in range(32):
                s.result[i] /= s.data[-i + 31]

    TV_i32_var_index_neg = [IO(), (0xAAAAAAAA, 0x55555555)]
    SV_i32_var_index_neg = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 32; i += 1) begin\n"
        "      __result[i] = data[0 - i + 31];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_index_neg(self):
        self.simulate(self.I32VarIndexNeg(), self.TV_i32_var_index_neg)
        self.translate(self.I32VarIndexNeg(), self.SV_i32_var_index_neg)

    # [forced_i32 << constant ...]
    #
    class I32VarIndexShift(Loop):
        @comb
        def update(s):
            for i in range(8):
                s.result[0 + (i << 2)] /= s.data[0 + (i << 2)]
                s.result[1 + (i << 2)] /= s.data[1 + (i << 2)]
                s.result[2 + (i << 2)] /= s.data[2 + (i << 2)]
                s.result[3 + (i << 2)] /= s.data[3 + (i << 2)]

    TV_i32_var_index_shift = [IO(), (0x12345678, 0x12345678)]
    SV_i32_var_index_shift = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 8; i += 1) begin\n"
        "      __result[0 + (i << 2)] = data[0 + (i << 2)];\n"
        "      __result[1 + (i << 2)] = data[1 + (i << 2)];\n"
        "      __result[2 + (i << 2)] = data[2 + (i << 2)];\n"
        "      __result[3 + (i << 2)] = data[3 + (i << 2)];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_index_shift(self):
        self.simulate(self.I32VarIndexShift(), self.TV_i32_var_index_shift)
        self.translate(self.I32VarIndexShift(), self.SV_i32_var_index_shift)

    # [forced_i32 in ?:]
    #
    class I32VarIndexCond(Loop):
        @build
        def condition(s):
            s.rev = Logic()
            s.rev @= s.data[31]

        @comb
        def update(s):
            for i in range(16):
                # condition ? forced_i32 : forced_i32
                s.result[i] /= s.data[31 - i if s.rev else i]
            for i in range(8):
                # condition ? forced_i32 : constant
                s.result[16 + i] /= s.data[15 - i if s.rev else 0]
                # condition ? constant : forced_i32
                s.result[24 + i] /= s.data[0 if s.rev else i]

    TV_i32_var_index_cond = [
        IO(),
        (0xAAAAAAAA, 0x00555555),
        (0x55555555, 0x55FF5555),
    ]
    SV_i32_var_index_cond = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 16; i += 1) begin\n"
        "      __result[i] = data[(rev ? 31 - i : i)];\n"
        "    end\n"
        "    for (logic [31:0] i_0 = 0; i_0 < 8; i_0 += 1) begin\n"
        "      __result[16 + i_0] = data[(rev ? 15 - i_0 : 0)];\n"
        "      __result[24 + i_0] = data[(rev ? 0 : i_0)];\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_index_cond(self):
        self.simulate(self.I32VarIndexCond(), self.TV_i32_var_index_cond)
        self.translate(self.I32VarIndexCond(), self.SV_i32_var_index_cond)


# Test nested for loop.
class TestNestedLoop(BaseTestCase):
    class Loop(RawModule):
        @build
        def ports(s):
            s.data = Input(32)
            s.result = Output(32)

    class IO(IOStruct):
        data = Input(32)
        result = Output(32)

    # Nested for loops
    #
    class NestedFor(Loop):
        @comb
        def update(s):
            for i in range(4):
                for j in range(8):
                    s.result[i * 8 + j] /= s.data[j]

    TV_nested_for = [IO(), (0xAB, 0xABABABAB), (0x12, 0x12121212)]
    SV_nested_for = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    for (logic [31:0] i = 0; i < 4; i += 1) begin\n"
        "      for (logic [31:0] j = 0; j < 8; j += 1) begin\n"
        "        __result[i * 8 + j] = data[j];\n"
        "      end\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_nested_for(self):
        self.simulate(self.NestedFor(), self.TV_nested_for)
        self.translate(self.NestedFor(), self.SV_nested_for)

    # forced_i32 << forced_i32
    #
    class I32VarShiftI32Var(Loop):
        @build
        def declare(s):
            s.tmp16 = Logic(16)
            s.result @= s.tmp16.ext(32)

        @comb
        def update(s):
            s.tmp16 /= 0
            for k in range(4):
                for i in range(4):
                    s.tmp16 /= s.tmp16 + (i << (k * 4))

    TV_i32_shift_i32 = [IO(), (None, 0x6666)]
    SV_i32_shift_i32 = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    tmp16 = 16'h0;\n"
        "    for (logic [31:0] k = 0; k < 4; k += 1) begin\n"
        "      for (logic [31:0] i = 0; i < 4; i += 1) begin\n"
        "        tmp16 = tmp16 + i << k * 32'h4[15:0];\n"
        "      end\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_i32_var_shift_i32_var(self):
        self.simulate(self.I32VarShiftI32Var(), self.TV_i32_shift_i32)
        self.translate(self.I32VarShiftI32Var(), self.SV_i32_shift_i32)

    # Loop variable in range bounds
    #
    class LoopVarRange(Loop):
        @comb
        def update(s):
            s.result /= 0
            for i in range(1, 5):
                for j in range(i, i * 2):
                    if s.data[j]:
                        s.result /= s.result + 1

    TV_loop_var_range = [IO(), (0, 0), (0xFFFFFFFF, 10)]
    SV_loop_var_range = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __result = 32'h0;\n"
        "    for (logic [31:0] i = 1; i < 5; i += 1) begin\n"
        "      for (logic [31:0] j = i; j < i * 2; j += 1) begin\n"
        "        if (data[j])\n"
        "          __result = __result + 32'h1;\n"
        "      end\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_loop_var_range(self):
        self.simulate(self.LoopVarRange(), self.TV_loop_var_range)
        self.translate(self.LoopVarRange(), self.SV_loop_var_range)

    # Loop variable in range step
    #
    class LoopVarStep(Loop):
        @comb
        def update(s):
            s.result /= 0
            for i in range(1, 3):
                for j in range(0, 32, i):
                    if s.data[j]:
                        s.result /= s.result + 1

    TV_loop_var_step = [IO(), (0, 0), (0xFFFFFFFF, 48), (0xAAAAAAAA, 16)]
    SV_loop_var_step = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    __result = 32'h0;\n"
        "    for (logic [31:0] i = 1; i < 3; i += 1) begin\n"
        "      for (logic [31:0] j = 0; j < 32; j += i) begin\n"
        "        if (data[j])\n"
        "          __result = __result + 32'h1;\n"
        "      end\n"
        "    end\n"
        "  end // always_comb\n"
    )

    def test_loop_var_step(self):
        self.simulate(self.LoopVarStep(), self.TV_loop_var_step)
        self.translate(self.LoopVarStep(), self.SV_loop_var_step)
