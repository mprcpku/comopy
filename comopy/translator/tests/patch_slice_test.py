# Tests for patching slice
#

import pytest

from comopy import *
from comopy.bits import b5, b32


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(trans_config=TranslatorConfig.debug()):
        yield


N = 8


# Test patching a single slice on the RHS of an assignment.
class TestSingleSliceRHS(BaseTestCase):
    class SliceRHS(RawModule):
        @build
        def port(s):
            s.in1 = Input(32)
            s.in2 = Input(32)
            s.out = Output(32)
            s.out @= s.in1 + s.in2

    # Inline RHS slice expressions, without spill wires.
    #
    class InlineSlice(SliceRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(16)

            # [int : int]: no patch
            s.a @= s.in1[8:24]
            # [bits : bits]
            s.b @= s.in1[b5(0) : b5(16)]
            # [bits : int]
            s.c @= s.in1[b5(6) + 2 : 24]

        @comb
        def update(s):
            # [int : forced_i32 + 1]
            s.d /= s.in2[1 : N * 2 + 1]
            # [b32 : b32 + int]
            s.e /= s.in2[b32(8) : b32(8) + 16]

    SV_inline = (
        "  assign a = in1[23:8];\n"
        '  // @patch-stmt {"id":"__InlineSlice__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  assign b = in1[{5'h0, 5'hF} +: 16];\n"
        " */\n"
        "  assign b = in1[5'hF : 5'h0];\n"
        '  // @patch-stmt {"id":"__InlineSlice__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  assign c = in1[{5'h6 + 5'h2, 32'h17} +: 16];\n"
        " */\n"
        "  assign c = in1[23 : 5'h6 + 5'h2];\n"
        "\n"
        "  // @comb update()\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__InlineSlice__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d = in2[{32'h1, _GEN} +: 16];\n"
        " */\n"
        "    d = in2[_GEN : 1];\n"
        '    // @patch-stmt {"id":"__InlineSlice__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    e = in2[{32'h8, 32'h8 + 32'h10 - 32'h1} +: 16];\n"
        " */\n"
        "    e = in2[8 + 16 - 1 : 8];\n"
        "  end // always_comb\n"
    )

    def test_inline_slice(self):
        self.translate(self.InlineSlice(), self.SV_inline)

    # Spilled RHS slice expressions in connections
    #
    class SpilledSliceConn(SliceRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(16)

            # [int : int]: no patch
            s.a @= s.in1[8:24]
            # [bits : bits]
            s.b @= s.in1[b5(0) : b5(16)] + s.a
            # [bits : int]
            s.c @= s.in1[b5(6) + 2 : 24] - s.b
            # [int : forced_i32 + 1]
            s.d @= s.c & s.in2[1 : N * 2 + 1]
            # [b32 : b32 + int]
            s.e @= s.d | s.in2[b32(8) : b32(8) + 16]

    SV_spilled_conn = (
        "  assign a = in1[23:8];\n"
        '  // @patch-stmt {"id":"__SpilledSliceConn__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSliceConn__T1 = "
        "in1[{5'h0, 5'hF} +: 16];\n"
        "  assign b = __SpilledSliceConn__T1 + a;\n"
        " */\n"
        "  assign b = in1[5'hF : 5'h0] + a;\n"
        '  // @patch-stmt {"id":"__SpilledSliceConn__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSliceConn__T2 = "
        "in1[{5'h6 + 5'h2, 32'h17} +: 16];\n"
        "  assign c = __SpilledSliceConn__T2 - b;\n"
        " */\n"
        "  assign c = in1[23 : 5'h6 + 5'h2] - b;\n"
        '  // @patch-stmt {"id":"__SpilledSliceConn__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "  wire       [15:0] __SpilledSliceConn__T3 = "
        "in2[{32'h1, _GEN} +: 16];\n"
        "  assign d = c & __SpilledSliceConn__T3;\n"
        " */\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "  assign d = c & in2[_GEN : 1];\n"
        '  // @patch-stmt {"id":"__SpilledSliceConn__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSliceConn__T4 = "
        "in2[{32'h8, 32'h8 + 32'h10 - 32'h1} +: 16];\n"
        "  assign e = d | __SpilledSliceConn__T4;\n"
        " */\n"
        "  assign e = d | in2[8 + 16 - 1 : 8];\n"
    )

    def test_spilled_slice_conn(self):
        self.translate(self.SpilledSliceConn(), self.SV_spilled_conn)

    # Spilled RHS slice expressions in a behavioral block
    #
    class SpilledSliceComb(SliceRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(16)

        @comb
        def update(s):
            # [int : int]: no patch
            s.a /= s.in1[8:24]
            # [bits : bits]
            s.b /= s.in1[b5(0) : b5(16)] + s.a
            # [bits : int]
            s.c /= s.in1[b5(6) + 2 : 24] - s.b
            # [int : forced_i32 + 1]
            s.d /= s.c & s.in2[1 : N * 2 + 1]
            # [b32 : b32 + int]
            s.e /= s.d | s.in2[b32(8) : b32(8) + 16]

    SV_spilled_comb = (
        "  // @comb update()\n"
        "/*   wire       [15:0] __SpilledSliceComb__T1"
        " = in1[{5'h0, 5'hF} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSliceComb__T2"
        " = in1[{5'h6 + 5'h2, 32'h17} +: 16]; */\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "/*   wire       [15:0] __SpilledSliceComb__T3"
        " = in2[{32'h1, _GEN} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSliceComb__T4"
        " = in2[{32'h8, 32'h8 + 32'h10 - 32'h1} +: 16]; */\n"
        "  always_comb begin\n"
        "    a = in1[23:8];\n"
        '    // @patch-stmt {"id":"__SpilledSliceComb__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    b = __SpilledSliceComb__T1 + a;\n"
        " */\n"
        "    b = in1[5'hF : 5'h0] + a;\n"
        '    // @patch-stmt {"id":"__SpilledSliceComb__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    c = __SpilledSliceComb__T2 - b;\n"
        " */\n"
        "    c = in1[23 : 5'h6 + 5'h2] - b;\n"
        '    // @patch-stmt {"id":"__SpilledSliceComb__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d = c & __SpilledSliceComb__T3;\n"
        " */\n"
        "    d = c & in2[_GEN : 1];\n"
        '    // @patch-stmt {"id":"__SpilledSliceComb__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    e = d | __SpilledSliceComb__T4;\n"
        " */\n"
        "    e = d | in2[8 + 16 - 1 : 8];\n"
        "  end // always_comb\n"
    )

    def test_spilled_slice_comb(self):
        self.translate(self.SpilledSliceComb(), self.SV_spilled_comb)


# Test patching multiple slices on the RHS of an assignment.
class TestMultipleSliceRHS(BaseTestCase):
    class SlicesRHS(RawModule):
        @build
        def port(s):
            s.in1 = Input(32)
            s.in2 = Input(32)
            s.out = Output(32)
            s.out @= s.in1 + s.in2

    # Multiple spilled RHS slice expressions in a single connection
    #
    class SpilledSlicesConn(SlicesRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

            # [bits : bits]
            s.a @= s.in1[b5(0) * 2 : b5(16)] + s.in2[b5(8) : b5(24)]
            # [bits : int]
            s.b @= s.in1[b5(6) + 2 : 24] - s.in2[8 : b5(8) * 3]
            # [int : forced_i32 + 1]
            s.c @= s.in1[N : N + 16] & s.in2[1 : N * 2 + 1]
            # [b32 : b32 + int]
            s.d @= s.in1[b32(8) + 8 : b32(32)] | s.in2[b32(8) : b32(8) + 16]

    SV_spilled_conn = (
        '  // @patch-stmt {"id":"__SpilledSlicesConn__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__SpilledSlicesConn__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSlicesConn__T1 = "
        "in1[{5'h0 * 5'h2, 5'hF} +: 16];\n"
        "  wire       [15:0] __SpilledSlicesConn__T2 = "
        "in2[{5'h8, 5'h17} +: 16];\n"
        "  assign a = __SpilledSlicesConn__T1 + __SpilledSlicesConn__T2;\n"
        " */\n"
        "  assign a = in1[5'hF : 5'h0 * 5'h2] + in2[5'h17 : 5'h8];\n"
        '  // @patch-stmt {"id":"__SpilledSlicesConn__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__SpilledSlicesConn__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSlicesConn__T3 = "
        "in1[{5'h6 + 5'h2, 32'h17} +: 16];\n"
        "  wire       [15:0] __SpilledSlicesConn__T4 = "
        "in2[{32'h8, 5'h8 * 5'h3 - 5'h1} +: 16];\n"
        "  assign b = __SpilledSlicesConn__T3 - __SpilledSlicesConn__T4;\n"
        " */\n"
        "  assign b = in1[23 : 5'h6 + 5'h2] - in2[5'h8 * 5'h3 - 5'h1 : 8];\n"
        '  // @patch-stmt {"id":"__SpilledSlicesConn__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__SpilledSlicesConn__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSlicesConn__T5 = "
        "in1[{N, N + 32'h10 - 32'h1} +: 16];\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "  wire       [15:0] __SpilledSlicesConn__T6 = "
        "in2[{32'h1, _GEN} +: 16];\n"
        "  assign c = __SpilledSlicesConn__T5 & __SpilledSlicesConn__T6;\n"
        " */\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "  assign c = in1[N + 16 - 1 : N] & in2[_GEN : 1];\n"
        '  // @patch-stmt {"id":"__SpilledSlicesConn__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__SpilledSlicesConn__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSlicesConn__T7 = "
        "in1[{32'h8 + 32'h8, 32'h1F} +: 16];\n"
        "  wire       [15:0] __SpilledSlicesConn__T8 = "
        "in2[{32'h8, 32'h8 + 32'h10 - 32'h1} +: 16];\n"
        "  assign d = __SpilledSlicesConn__T7 | __SpilledSlicesConn__T8;\n"
        " */\n"
        "  assign d = in1[31 : 8 + 8] | in2[8 + 16 - 1 : 8];\n"
    )

    def test_spilled_slices_conn(self):
        self.translate(self.SpilledSlicesConn(), self.SV_spilled_conn)

    # Multiple spilled RHS slice expressions in a single statement
    #
    class SpilledSlicesComb(SlicesRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

        @comb
        def update(s):
            # [bits : bits]
            s.a /= s.in1[b5(0) * 2 : b5(16)] + s.in2[b5(8) : b5(24)]
            # [bits : int]
            s.b /= s.in1[b5(6) + 2 : 24] - s.in2[8 : b5(8) * 3]
            # [forced_i32 : forced_i32 + 1]
            s.c /= s.in1[N : N + 16] & s.in2[1 : N * 2 + 1]
            # [b32 : b32 + int]
            s.d /= s.in1[b32(8) + 8 : b32(32)] | s.in2[b32(8) : b32(8) + 16]

    SV_spilled_comb = (
        "  // @comb update()\n"
        "/*   wire       [15:0] __SpilledSlicesComb__T1"
        " = in1[{5'h0 * 5'h2, 5'hF} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSlicesComb__T2"
        " = in2[{5'h8, 5'h17} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSlicesComb__T3"
        " = in1[{5'h6 + 5'h2, 32'h17} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSlicesComb__T4"
        " = in2[{32'h8, 5'h8 * 5'h3 - 5'h1} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSlicesComb__T5"
        " = in1[{N, N + 32'h10 - 32'h1} +: 16]; */\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "/*   wire       [15:0] __SpilledSlicesComb__T6"
        " = in2[{32'h1, _GEN} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSlicesComb__T7"
        " = in1[{32'h8 + 32'h8, 32'h1F} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSlicesComb__T8"
        " = in2[{32'h8, 32'h8 + 32'h10 - 32'h1} +: 16]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__SpilledSlicesComb__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SpilledSlicesComb__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    a = __SpilledSlicesComb__T1 + __SpilledSlicesComb__T2;\n"
        " */\n"
        "    a = in1[5'hF : 5'h0 * 5'h2] + in2[5'h17 : 5'h8];\n"
        '    // @patch-stmt {"id":"__SpilledSlicesComb__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SpilledSlicesComb__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    b = __SpilledSlicesComb__T3 - __SpilledSlicesComb__T4;\n"
        " */\n"
        "    b = in1[23 : 5'h6 + 5'h2] - in2[5'h8 * 5'h3 - 5'h1 : 8];\n"
        '    // @patch-stmt {"id":"__SpilledSlicesComb__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SpilledSlicesComb__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    c = __SpilledSlicesComb__T5 & __SpilledSlicesComb__T6;\n"
        " */\n"
        "    c = in1[N + 16 - 1 : N] & in2[_GEN : 1];\n"
        '    // @patch-stmt {"id":"__SpilledSlicesComb__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SpilledSlicesComb__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d = __SpilledSlicesComb__T7 | __SpilledSlicesComb__T8;\n"
        " */\n"
        "    d = in1[31 : 8 + 8] | in2[8 + 16 - 1 : 8];\n"
        "  end // always_comb\n"
    )

    def test_spilled_slices_comb(self):
        self.translate(self.SpilledSlicesComb(), self.SV_spilled_comb)

    # Spilled RHS slice expressions with duplicate slices
    #
    class SpilledSameSlice(SlicesRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

            # [bits : bits]
            s.a @= s.in1[b5(8) : b5(24)] + s.in2[b5(8) : b5(24)]
            # [bits : int]
            s.b @= s.in1[b5(6) + 2 : 24] - s.in1[b5(6) + 2 : 24]

        @comb
        def update(s):
            # [forced_i32 : forced_i32]
            s.c /= s.in1[N : N + 16] & s.in1[N : N + 16]
            # [b32 : b32]
            s.d /= s.in1[b32(8) + 8 : b32(32)] | s.in1[b32(8) + 8 : b32(32)]

    SV_same_slice = (
        '  // @patch-stmt {"id":"__SpilledSameSlice__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__SpilledSameSlice__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSameSlice__T1 = "
        "in1[{5'h8, 5'h17} +: 16];\n"
        "  wire       [15:0] __SpilledSameSlice__T2 = "
        "in2[{5'h8, 5'h17} +: 16];\n"
        "  assign a = __SpilledSameSlice__T1 + __SpilledSameSlice__T2;\n"
        " */\n"
        "  assign a = in1[5'h17 : 5'h8] + in2[5'h17 : 5'h8];\n"
        '  // @patch-stmt {"id":"__SpilledSameSlice__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__SpilledSameSlice__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSameSlice__T3 = "
        "in1[{5'h6 + 5'h2, 32'h17} +: 16];\n"
        "  wire       [15:0] __SpilledSameSlice__T4 = "
        "in1[{5'h6 + 5'h2, 32'h17} +: 16];\n"
        "  assign b = __SpilledSameSlice__T3 - __SpilledSameSlice__T4;\n"
        " */\n"
        "  assign b = in1[23 : 5'h6 + 5'h2] - in1[23 : 5'h6 + 5'h2];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [15:0] __SpilledSameSlice__T5"
        " = in1[{N, N + 32'h10 - 32'h1} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSameSlice__T6"
        " = in1[{N, N + 32'h10 - 32'h1} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSameSlice__T7"
        " = in1[{32'h8 + 32'h8, 32'h1F} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSameSlice__T8"
        " = in1[{32'h8 + 32'h8, 32'h1F} +: 16]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__SpilledSameSlice__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SpilledSameSlice__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    c = __SpilledSameSlice__T5 & __SpilledSameSlice__T6;\n"
        " */\n"
        "    c = in1[N + 16 - 1 : N] & in1[N + 16 - 1 : N];\n"
        '    // @patch-stmt {"id":"__SpilledSameSlice__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SpilledSameSlice__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d = __SpilledSameSlice__T7 | __SpilledSameSlice__T8;\n"
        " */\n"
        "    d = in1[31 : 8 + 8] | in1[31 : 8 + 8];\n"
        "  end // always_comb\n"
    )

    def test_spilled_same_slice(self):
        self.translate(self.SpilledSameSlice(), self.SV_same_slice)

    # Mix of spilled RHS slices and a slices without patching
    #
    class MixNoPatchSlice(SlicesRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

            # [bits : bits]
            s.a @= (
                s.in1[b5(0) * 2 : b5(16)] + s.in2[b5(8) : b5(24)] & s.in1[8:24]
            )
            # [bits : int]
            s.b @= s.in1[b5(6) + 2 : 24] | s.in1[:16] - s.in2[8 : b5(8) * 3]

        @comb
        def update(s):
            # [forced_i32 : forced_i32 + 1]
            s.c /= s.in1[N : N + 16] & s.in2[1 : N * 2 + 1] + s.in2[16:]
            # [b32 : b32 + int]
            s.d /= (
                s.in1[b32(8) + 8 : b32(32)]
                | s.in2[b32(8) : b32(8) + 16] ^ s.in1[4:20]
            )

    SV_mix_no_patch = (
        '  // @patch-stmt {"id":"__MixNoPatchSlice__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__MixNoPatchSlice__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __MixNoPatchSlice__T1 = "
        "in1[{5'h0 * 5'h2, 5'hF} +: 16];\n"
        "  wire       [15:0] __MixNoPatchSlice__T2 = "
        "in2[{5'h8, 5'h17} +: 16];\n"
        "  assign a = __MixNoPatchSlice__T1 + __MixNoPatchSlice__T2 "
        "& in1[23:8];\n"
        " */\n"
        "  assign a = in1[5'hF : 5'h0 * 5'h2] + in2[5'h17 : 5'h8] "
        "& in1[23:8];\n"
        '  // @patch-stmt {"id":"__MixNoPatchSlice__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__MixNoPatchSlice__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __MixNoPatchSlice__T3 = "
        "in1[{5'h6 + 5'h2, 32'h17} +: 16];\n"
        "  wire       [15:0] __MixNoPatchSlice__T4 = "
        "in2[{32'h8, 5'h8 * 5'h3 - 5'h1} +: 16];\n"
        "  assign b = __MixNoPatchSlice__T3 | in1[15:0] - "
        "__MixNoPatchSlice__T4;\n"
        " */\n"
        "  assign b = in1[23 : 5'h6 + 5'h2] | in1[15:0] - "
        "in2[5'h8 * 5'h3 - 5'h1 : 8];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [15:0] __MixNoPatchSlice__T5"
        " = in1[{N, N + 32'h10 - 32'h1} +: 16]; */\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "/*   wire       [15:0] __MixNoPatchSlice__T6"
        " = in2[{32'h1, _GEN} +: 16]; */\n"
        "/*   wire       [15:0] __MixNoPatchSlice__T7"
        " = in1[{32'h8 + 32'h8, 32'h1F} +: 16]; */\n"
        "/*   wire       [15:0] __MixNoPatchSlice__T8"
        " = in2[{32'h8, 32'h8 + 32'h10 - 32'h1} +: 16]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__MixNoPatchSlice__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__MixNoPatchSlice__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    c = __MixNoPatchSlice__T5 & __MixNoPatchSlice__T6 + in2[31:16];\n"
        " */\n"
        "    c = in1[N + 16 - 1 : N] & in2[_GEN : 1] + in2[31:16];\n"
        '    // @patch-stmt {"id":"__MixNoPatchSlice__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__MixNoPatchSlice__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d = __MixNoPatchSlice__T7 | __MixNoPatchSlice__T8 ^ in1[19:4];\n"
        " */\n"
        "    d = in1[31 : 8 + 8] | in2[8 + 16 - 1 : 8] ^ in1[19:4];\n"
        "  end // always_comb\n"
    )

    def test_mix_no_patch_index(self):
        self.translate(self.MixNoPatchSlice(), self.SV_mix_no_patch)


# Test patching a slice on the LHS of an assignment.
class TestSliceLHS(BaseTestCase):
    class SliceLHS(RawModule):
        @build
        def port(s):
            s.in1 = Input(32)
            s.in2 = Input(32)
            s.out = Output(32)

    # Only LHS slice expressions with patching
    #
    class OnlyLHS(SliceLHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

            # [int : int]: no patch
            s.out[:16] @= s.a + s.b
            # [int : $bits()]: TODO
            s.out[16:] @= s.c + s.d

        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # [bits ： bits]
            s.a[b5(0) : b5(4)] /= -1
            # [bits : int]
            s.b[b5(4) + 1 : 16] /= -1
            # [int : forced_i32 + 1]
            s.c[: N + 1] /= -1
            # [b32 : b32 + int]
            s.d[b32(8) : b32(8) + 4] /= -1

    SV_only_lhs = (
        '  // @patch-stmt {"id":"__OnlyLHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2:\\\\1] \\\\3","reason":"LHS slice"}\n'
        "/*\n"
        "  assign __out[{32'h0, 32'hF} +: 16] = a + b;\n"
        " */\n"
        "  assign __out[15:0] = a + b;\n"
        '  // @patch-stmt {"id":"__OnlyLHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2:\\\\1] \\\\3","reason":"LHS slice"}\n'
        "/*\n"
        "  assign __out[{32'h10, 32'h1F} +: 16] = c + d;\n"
        " */\n"
        "  assign __out[31:16] = c + d;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = 16'h0;\n"
        "    b = 16'h0;\n"
        "    c = 16'h0;\n"
        "    d = 16'h0;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        "/*\n"
        "    a[{5'h0, 5'h3} +: 4] = 4'hF;\n"
        " */\n"
        "    a[5'h3 : 5'h0] = 4'hF;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 11\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        "/*\n"
        "    b[{5'h4 + 5'h1, 32'hF} +: 11] = 11'h7FF;\n"
        " */\n"
        "    b[15 : 5'h4 + 5'h1] = 11'h7FF;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 9\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        "/*\n"
        "    c[{32'h0, N} +: 9] = 9'h1FF;\n"
        " */\n"
        "    c[N : 0] = 9'h1FF;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        "/*\n"
        "    d[{32'h8, 32'h8 + 32'h4 - 32'h1} +: 4] = 4'hF;\n"
        " */\n"
        "    d[8 + 4 - 1 : 8] = 4'hF;\n"
        "  end // always_comb\n"
    )

    def test_only_lhs(self):
        self.translate(self.OnlyLHS(), self.SV_only_lhs)

    # LHS and inline RHS slice expressions without spill wires
    #
    class LHSInlineRHS(SliceLHS):
        @build
        def build_all(s):
            s.a = Logic(32)
            s.b = Logic(32)
            s.c = Logic(32)
            s.d = Logic(32)

            s.out[0 : N * 2] @= s.in1[b5(0) * 2 : b5(16)]
            s.out[b5(7) * 2 + 2 :] @= s.in1[b5(6) + 2 : 24]

        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # [bits ： bits]
            s.a[b5(4) : b5(4) + 16] /= s.in1[b5(0) * 2 : b5(16)]
            # [bits : int]
            s.b[b5(2) * 2 + 2 : 22] /= s.in2[8 : b5(8) * 3]
            # [forced_i32 : forced_i32 + 1]
            s.c[: N * 2] /= s.in1[N : N + 16]
            # [b32 : b32 + int]
            s.d[b32(0) + 4 : b32(20)] /= s.in2[b32(8) : b32(8) + 16]

    SV_lhs_inline_rhs = (
        '  // @patch-stmt {"id":"__LHSInlineRHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '  // @patch-stmt {"id":"__LHSInlineRHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  assign __out[{32'h0, N * 32'h2 - 32'h1} +: 16] = "
        "in1[{5'h0 * 5'h2, 5'hF} +: 16];\n"
        " */\n"
        "  assign __out[N * 2 - 1 : 0] = in1[5'hF : 5'h0 * 5'h2];\n"
        '  // @patch-stmt {"id":"__LHSInlineRHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '  // @patch-stmt {"id":"__LHSInlineRHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  assign __out[{5'h7 * 5'h2 + 5'h2, 32'h1F} +: 16] = "
        "in1[{5'h6 + 5'h2, 32'h17} +: 16];\n"
        " */\n"
        "  assign __out[31 : 5'h7 * 5'h2 + 5'h2] = in1[23 : 5'h6 + 5'h2];\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = 32'h0;\n"
        "    b = 32'h0;\n"
        "    c = 32'h0;\n"
        "    d = 32'h0;\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    a[{5'h4, 5'h4 - 5'h10 - 5'h1} +: 16] = "
        "in1[{5'h0 * 5'h2, 5'hF} +: 16];\n"
        " */\n"
        "    a[5'h4 - 5'h10 - 5'h1 : 5'h4] = in1[5'hF : 5'h0 * 5'h2];\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    b[{5'h2 * 5'h2 + 5'h2, 32'h15} +: 16] = "
        "in2[{32'h8, 5'h8 * 5'h3 - 5'h1} +: 16];\n"
        " */\n"
        "    b[21 : 5'h2 * 5'h2 + 5'h2] = in2[5'h8 * 5'h3 - 5'h1 : 8];\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T9",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T10",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    c[{32'h0, N * 32'h2 - 32'h1} +: 16] = "
        "in1[{N, N + 32'h10 - 32'h1} +: 16];\n"
        " */\n"
        "    c[N * 2 - 1 : 0] = in1[N + 16 - 1 : N];\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T11",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T12",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d[{32'h0 + 32'h4, 32'h13} +: 16] = "
        "in2[{32'h8, 32'h8 + 32'h10 - 32'h1} +: 16];\n"
        " */\n"
        "    d[19 : 0 + 4] = in2[8 + 16 - 1 : 8];\n"
        "  end // always_comb\n"
    )

    def test_lhs_inline_rhs(self):
        self.translate(self.LHSInlineRHS(), self.SV_lhs_inline_rhs)

    # LHS and spilled RHS slice expressions
    #
    class LHSSpilledRHS(SliceLHS):
        @build
        def build_all(s):
            s.a = Logic(32)
            s.b = Logic(32)
            s.c = Logic(32)
            s.d = Logic(32)

            s.out[0 : N * 2] @= (
                s.in1[b5(0) * 2 : b5(16)] + s.in2[b5(8) : b5(24)]
            )
            s.out[b5(7) * 2 + 2 :] @= (
                s.in1[b5(6) + 2 : 24] - s.in2[1 : N * 2 + 1]
            )

        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # [bits ： bits]
            s.a[b5(4) : b5(4) + 16] /= (
                s.in1[b5(0) * 2 : b5(16)] + s.in2[b5(8) : b5(24)]
            )
            # [bits : int]
            s.b[b5(2) * 2 + 2 : 22] /= (
                s.in1[b5(6) + 2 : 24] - s.in2[8 : b5(8) * 3]
            )
            # [forced_i32 : forced_i32 + 1]
            s.c[: N * 2] /= s.in1[N : N + 16] & s.in2[1 : N * 2 + 1]
            # [b32 : b32 + int]
            s.d[b32(0) + 4 : b32(20)] /= (
                s.in1[b32(8) + 8 : b32(32)] | s.in2[b32(8) : b32(8) + 16]
            )

    SV_lhs_spilled_rhs = (
        '  // @patch-stmt {"id":"__LHSSpilledRHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '  // @patch-stmt {"id":"__LHSSpilledRHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__LHSSpilledRHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __LHSSpilledRHS__T2 = "
        "in1[{5'h0 * 5'h2, 5'hF} +: 16];\n"
        "  wire       [15:0] __LHSSpilledRHS__T3 = "
        "in2[{5'h8, 5'h17} +: 16];\n"
        "  assign __out[{32'h0, N * 32'h2 - 32'h1} +: 16] =\n"
        "    __LHSSpilledRHS__T2 + __LHSSpilledRHS__T3;\n"
        " */\n"
        "  assign __out[N * 2 - 1 : 0] =\n"
        "    in1[5'hF : 5'h0 * 5'h2] + in2[5'h17 : 5'h8];\n"
        '  // @patch-stmt {"id":"__LHSSpilledRHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '  // @patch-stmt {"id":"__LHSSpilledRHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__LHSSpilledRHS__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [15:0] __LHSSpilledRHS__T5 = "
        "in1[{5'h6 + 5'h2, 32'h17} +: 16];\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "  wire       [15:0] __LHSSpilledRHS__T6 = "
        "in2[{32'h1, _GEN} +: 16];\n"
        "  assign __out[{5'h7 * 5'h2 + 5'h2, 32'h1F} +: 16] =\n"
        "    __LHSSpilledRHS__T5 - __LHSSpilledRHS__T6;\n"
        " */\n"
        "  wire       [31:0] _GEN = N * 32'h2;\n"
        "  assign __out[31 : 5'h7 * 5'h2 + 5'h2] =\n"
        "    in1[23 : 5'h6 + 5'h2] - in2[_GEN : 1];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [15:0] __LHSSpilledRHS__T8 = "
        "in1[{5'h0 * 5'h2, 5'hF} +: 16]; */\n"
        "/*   wire       [15:0] __LHSSpilledRHS__T9 = "
        "in2[{5'h8, 5'h17} +: 16]; */\n"
        "/*   wire       [15:0] __LHSSpilledRHS__T11 = "
        "in1[{5'h6 + 5'h2, 32'h17} +: 16]; */\n"
        "/*   wire       [15:0] __LHSSpilledRHS__T12 = "
        "in2[{32'h8, 5'h8 * 5'h3 - 5'h1} +: 16]; */\n"
        "/*   wire       [15:0] __LHSSpilledRHS__T14 = "
        "in1[{N, N + 32'h10 - 32'h1} +: 16]; */\n"
        "  wire       [31:0] _GEN_0 = N * 32'h2;\n"
        "/*   wire       [15:0] __LHSSpilledRHS__T15 = "
        "in2[{32'h1, _GEN_0} +: 16]; */\n"
        "/*   wire       [15:0] __LHSSpilledRHS__T17 = "
        "in1[{32'h8 + 32'h8, 32'h1F} +: 16]; */\n"
        "/*   wire       [15:0] __LHSSpilledRHS__T18 = "
        "in2[{32'h8, 32'h8 + 32'h10 - 32'h1} +: 16]; */\n"
        "  always_comb begin\n"
        "    a = 32'h0;\n"
        "    b = 32'h0;\n"
        "    c = 32'h0;\n"
        "    d = 32'h0;\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T9",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    a[{5'h4, 5'h4 - 5'h10 - 5'h1} +: 16] = "
        "__LHSSpilledRHS__T8 + __LHSSpilledRHS__T9;\n"
        " */\n"
        "    a[5'h4 - 5'h10 - 5'h1 : 5'h4] = "
        "in1[5'hF : 5'h0 * 5'h2] + in2[5'h17 : 5'h8];\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T10",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T11",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T12",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    b[{5'h2 * 5'h2 + 5'h2, 32'h15} +: 16] = "
        "__LHSSpilledRHS__T11 - __LHSSpilledRHS__T12;\n"
        " */\n"
        "    b[21 : 5'h2 * 5'h2 + 5'h2] = "
        "in1[23 : 5'h6 + 5'h2] - in2[5'h8 * 5'h3 - 5'h1 : 8];\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T13",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T14",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T15",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    c[{32'h0, N * 32'h2 - 32'h1} +: 16] = "
        "__LHSSpilledRHS__T14 & __LHSSpilledRHS__T15;\n"
        " */\n"
        "    c[N * 2 - 1 : 0] = "
        "in1[N + 16 - 1 : N] & in2[_GEN_0 : 1];\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T16",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T17",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T18",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d[{32'h0 + 32'h4, 32'h13} +: 16] = "
        "__LHSSpilledRHS__T17 | __LHSSpilledRHS__T18;\n"
        " */\n"
        "    d[19 : 0 + 4] = in1[31 : 8 + 8] | in2[8 + 16 - 1 : 8];\n"
        "  end // always_comb\n"
    )

    def test_lhs_spilled_rhs(self):
        self.translate(self.LHSSpilledRHS(), self.SV_lhs_spilled_rhs)

    # Non-blocking assignments to LHS indices with patching
    #
    class NBAssignLHS(Module):
        @build
        def port(s):
            s.reset = Input()
            s.in1 = Input(32)
            s.in2 = Input(32)
            s.out = Output(32)

            s.a = Logic(32)
            s.b = Logic(32)
            s.c = Logic(32)
            s.d = Logic(32)

        @seq
        def update_ff(s):
            s.out[0 : N * 2] <<= s.in1[b5(0) * 2 : b5(16)]
            s.out[b5(7) * 2 + 2 :] <<= s.in1[b5(6) + 2 : 24]

            if s.reset:
                s.a <<= 0
                s.b <<= 0
                s.c <<= 0
                s.d <<= 0
            else:
                # [bits ： bits]
                s.a[b5(4) : b5(4) + 16] <<= s.in1[b5(0) * 2 : b5(16)]
                # [bits : int]
                s.b[b5(2) * 2 + 2 : 22] <<= s.in2[8 : b5(8) * 3]
                # [forced_i32 : forced_i32 + 1]
                s.c[: N * 2] <<= s.in1[N : N + 16]
                # [b32 : b32 + int]
                s.d[b32(0) + 4 : b32(20)] <<= s.in2[b32(8) : b32(8) + 16]

    SV_nba_assign_lhs = (
        "  // @seq update_ff()\n"
        "/*   wire       [15:0] __NBAssignLHS__T6 = "
        "in1[{5'h0 * 5'h2, 5'hF} +: 16]; */\n"
        "/*   wire       [15:0] __NBAssignLHS__T8 = "
        "in2[{32'h8, 5'h8 * 5'h3 - 5'h1} +: 16]; */\n"
        "/*   wire       [15:0] __NBAssignLHS__T10 = "
        "in1[{N, N + 32'h10 - 32'h1} +: 16]; */\n"
        "/*   wire       [15:0] __NBAssignLHS__T12 = "
        "in2[{32'h8, 32'h8 + 32'h10 - 32'h1} +: 16]; */\n"
        "/*   wire       [15:0] __NBAssignLHS__T2 = "
        "in1[{5'h0 * 5'h2, 5'hF} +: 16]; */\n"
        "/*   wire       [15:0] __NBAssignLHS__T4 = "
        "in1[{5'h6 + 5'h2, 32'h17} +: 16]; */\n"
        "  always @(posedge clk) begin\n"
        '    // @patch-stmt {"id":"__NBAssignLHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__NBAssignLHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    __out[{32'h0, N * 32'h2 - 32'h1} +: 16] <= __NBAssignLHS__T2;\n"
        " */\n"
        "    __out[N * 2 - 1 : 0] <= in1[5'hF : 5'h0 * 5'h2];\n"
        '    // @patch-stmt {"id":"__NBAssignLHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '    // @patch-stmt {"id":"__NBAssignLHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    __out[{5'h7 * 5'h2 + 5'h2, 32'h1F} +: 16] <= __NBAssignLHS__T4;\n"
        " */\n"
        "    __out[31 : 5'h7 * 5'h2 + 5'h2] <= in1[23 : 5'h6 + 5'h2];\n"
        "    if (reset) begin\n"
        "      a <= 32'h0;\n"
        "      b <= 32'h0;\n"
        "      c <= 32'h0;\n"
        "      d <= 32'h0;\n"
        "    end\n"
        "    else begin\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "      a[{5'h4, 5'h4 - 5'h10 - 5'h1} +: 16] <= __NBAssignLHS__T6;\n"
        " */\n"
        "      a[5'h4 - 5'h10 - 5'h1 : 5'h4] <= in1[5'hF : 5'h0 * 5'h2];\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "      b[{5'h2 * 5'h2 + 5'h2, 32'h15} +: 16] <= __NBAssignLHS__T8;\n"
        " */\n"
        "      b[21 : 5'h2 * 5'h2 + 5'h2] <= in2[5'h8 * 5'h3 - 5'h1 : 8];\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T9",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T10",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "      c[{32'h0, N * 32'h2 - 32'h1} +: 16] <= __NBAssignLHS__T10;\n"
        " */\n"
        "      c[N * 2 - 1 : 0] <= in1[N + 16 - 1 : N];\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T11",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2 : \\\\1] \\\\3","reason":"LHS slice"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T12",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "      d[{32'h0 + 32'h4, 32'h13} +: 16] <= __NBAssignLHS__T12;\n"
        " */\n"
        "      d[19 : 0 + 4] <= in2[8 + 16 - 1 : 8];\n"
        "    end\n"
        "  end // always @(posedge)\n"
    )

    def test_nba_assign_lhs(self):
        self.translate(self.NBAssignLHS(), self.SV_nba_assign_lhs)


# Test patching slice expressions in a concatenation.
class TestSliceInConcat(BaseTestCase):
    # In a RHS concatenation
    #
    class InConcatRHS(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(32)
            s.out = Output(8)

            s.a = Logic(8)
            s.b = Logic(8)
            s.out @= s.a | s.b

            s.a @= cat(
                s.in_[N + 22 : N + 24],
                s.in_[N + 14 : N + 16],
                s.in_[N + 6 : N + 8],
                s.in_[N - 2 : N],
            )

        @comb
        def update(s):
            s.b /= cat(
                s.in_[N - 2 : N],
                s.in_[N + 6 : N + 8],
                s.in_[N + 14 : N + 16],
                s.in_[N + 22 : N + 24],
            )

    SV_in_concat_rhs = (
        '  // @patch-stmt {"id":"__InConcatRHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__InConcatRHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__InConcatRHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__InConcatRHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "  wire       [1:0]  __InConcatRHS__T1 = "
        "in_[{N + 32'h16, N + 32'h18 - 32'h1} +: 2];\n"
        "  wire       [1:0]  __InConcatRHS__T2 = "
        "in_[{N + 32'hE, N + 32'h10 - 32'h1} +: 2];\n"
        "  wire       [1:0]  __InConcatRHS__T3 = "
        "in_[{N + 32'h6, N + 32'h8 - 32'h1} +: 2];\n"
        "  wire       [1:0]  __InConcatRHS__T4 = "
        "in_[{N - 32'h2, N - 32'h1} +: 2];\n"
        "  assign a = {__InConcatRHS__T1, __InConcatRHS__T2, "
        "__InConcatRHS__T3, __InConcatRHS__T4};\n"
        " */\n"
        "  assign a = {in_[N + 24 - 1 : N + 22], in_[N + 16 - 1 : N + 14], "
        "in_[N + 8 - 1 : N + 6], in_[N - 1 : N - 2]};\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [1:0]  __InConcatRHS__T5 = "
        "in_[{N - 32'h2, N - 32'h1} +: 2]; */\n"
        "/*   wire       [1:0]  __InConcatRHS__T6 = "
        "in_[{N + 32'h6, N + 32'h8 - 32'h1} +: 2]; */\n"
        "/*   wire       [1:0]  __InConcatRHS__T7 = "
        "in_[{N + 32'hE, N + 32'h10 - 32'h1} +: 2]; */\n"
        "/*   wire       [1:0]  __InConcatRHS__T8 = "
        "in_[{N + 32'h16, N + 32'h18 - 32'h1} +: 2]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__InConcatRHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__InConcatRHS__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__InConcatRHS__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__InConcatRHS__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    b = {__InConcatRHS__T5, __InConcatRHS__T6, __InConcatRHS__T7, "
        "__InConcatRHS__T8};\n"
        " */\n"
        "    b = {in_[N - 1 : N - 2], in_[N + 8 - 1 : N + 6], "
        "in_[N + 16 - 1 : N + 14], in_[N + 24 - 1 : N + 22]};\n"
        "  end // always_comb\n"
    )

    def test_in_concat_rhs(self):
        self.translate(self.InConcatRHS(), self.SV_in_concat_rhs)

    # In a LHS concatenation
    #
    class InConcatLHS(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(8)
            s.sel = Input(5)
            s.out = Output(32)

        @comb
        def update(s):
            s.out /= 0
            cat(
                s.out[N - 2 : N],
                s.out[N + 6 : N + 8],
                s.out[N + 14 : N + 16],
                s.out[N + 22 : N + 24],
            )[:] /= s.in_

    SV_in_concat_lhs = (
        "  // @comb update()\n"
        "/*   wire       [1:0]  __InConcatLHS__T1 = "
        "__out[{N - 32'h2, N - 32'h1} +: 2]; */\n"
        "/*   wire       [1:0]  __InConcatLHS__T2 = "
        "__out[{N + 32'h6, N + 32'h8 - 32'h1} +: 2]; */\n"
        "/*   wire       [1:0]  __InConcatLHS__T3 = "
        "__out[{N + 32'hE, N + 32'h10 - 32'h1} +: 2]; */\n"
        "/*   wire       [1:0]  __InConcatLHS__T4 = "
        "__out[{N + 32'h16, N + 32'h18 - 32'h1} +: 2]; */\n"
        "  always_comb begin\n"
        "    __out = 32'h0;\n"
        '    // @patch-stmt {"id":"__InConcatLHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__InConcatLHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__InConcatLHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__InConcatLHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 2\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    {__InConcatLHS__T1, __InConcatLHS__T2, __InConcatLHS__T3, "
        "__InConcatLHS__T4} = in_;\n"
        " */\n"
        "    {__out[N - 1 : N - 2], __out[N + 8 - 1 : N + 6], "
        "__out[N + 16 - 1 : N + 14], __out[N + 24 - 1 : N + 22]} = in_;\n"
        "  end // always_comb\n"
    )

    def test_in_concat_lhs(self):
        self.translate(self.InConcatLHS(), self.SV_in_concat_lhs)


# Test mixed index/slice/part-select expressions.
class TestMixed(BaseTestCase):
    class Memory(Module):
        DEPTH = ModuleParam(256)

        @build
        def ports(s):
            s.addr = Input(32)
            s.data_in = Input(32)
            s.write = Input()
            s.byte_en = Input(4)
            s.data_out = Output(32)

        @build
        def memory(s):
            s.DW = clog2(s.DEPTH)
            s.mem = Logic(32) @ s.DEPTH

        @seq
        def read_date(s):
            s.data_out <<= s.mem[s.addr[2 : s.DW + 2]]

        @seq
        def write_data(s):
            for i in range(4):
                if s.write and s.byte_en[i]:
                    s.mem[s.addr[2, s.DW]][i * 8, 8] <<= s.data_in[i * 8, 8]

    SV_memory = (
        "module Memory\n"
        "  #(parameter DEPTH = 256) (\n"
        "  input         clk,\n"
        "  input  [31:0] addr,\n"
        "                data_in,\n"
        "  input         write,\n"
        "  input  [3:0]  byte_en,\n"
        "  output [31:0] data_out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic      [31:0] __data_out;\n"
        "\n"
        "  // Local parameters\n"
        "  localparam [31:0] DW = $clog2($unsigned(DEPTH));\n"
        "\n"
        "  logic      [31:0] mem[0:DEPTH - 1];\n"
        "\n"
        "  // @seq read_date()\n"
        "/*   wire       [7:0]  __Memory__T1 = "
        "addr[{32'h2, DW + 32'h2 - 32'h1} +: 8]; */\n"
        "  always @(posedge clk) begin\n"
        '    // @patch-stmt {"id":"__Memory__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    __data_out <= mem[__Memory__T1];\n"
        " */\n"
        "    __data_out <= mem[addr[DW + 2 - 1 : 2]];\n"
        "  end // always @(posedge)\n"
        "\n"
        "  // @seq write_data()\n"
        "/*   wire       [7:0]  __Memory__T3 = addr[{32'h2, DW} +: 8]; */\n"
        "  always @(posedge clk) begin\n"
        "    for (logic [31:0] i = 0; i < 4; i += 1) begin\n"
        '      // @patch-stmt {"id":"__Memory__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]",'
        '"new":"[\\\\1]","reason":"RHS index"}\n'
        "/*\n"
        "      if (write & byte_en[i + 32'h0 +: 1]) begin\n"
        " */\n"
        "      if (write & byte_en[i]) begin\n"
        '        // @patch-stmt {"id":"__Memory__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "        mem[__Memory__T3][i * 32'h8 +: 8] <= "
        "data_in[i * 32'h8 +: 8];\n"
        " */\n"
        "        mem[addr[2 +: DW]][i * 8 +: 8] <= data_in[i * 8 +: 8];\n"
        "      end\n"
        "    end\n"
        "  end // always @(posedge)\n"
        "\n"
        "  assign data_out = __data_out;\n"
        "endmodule\n"
    )

    def test_memory(self):
        self.translate(self.Memory(), self.SV_memory)
