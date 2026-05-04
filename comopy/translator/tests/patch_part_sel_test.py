# Tests for patching part-select.
#

import pytest

from comopy import *
from comopy.bits import b4, b5, b32


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(trans_config=TranslatorConfig.debug()):
        yield


N = 8


# Test patching a single part-select on the RHS of an assignment.
class TestSinglePartSelRHS(BaseTestCase):
    class PartSelRHS(RawModule):
        @build
        def port(s):
            s.in1 = Input(32)
            s.in2 = Input(32)
            s.sel1 = Input(5)
            s.sel2 = Input(5)
            s.out = Output(32)
            s.out @= s.in1 + s.in2

    # Inline RHS part-select expressions, without spill wires.
    class InlinePartSel(PartSelRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(16)

            # [var, -int]: no patch
            s.a @= s.in1[s.sel1 + 16, -16]
            # [var, bits]
            s.b @= s.in1[s.sel1, b5(8) * 2]
            # [bits, bits, DESC]
            s.c @= s.in1[b5(8) * 2 + 4, b5(16), DESC]

        @comb
        def update(s):
            # [var, forced_i32]
            s.d /= s.in2[s.sel2, N * 2]
            # [var, b32, TRUE]
            s.e /= s.in2[s.sel2 + 8 * 2, b32(8) * 2, TRUE]

    SV_inline = (
        "  assign a = in1[sel1 - 5'h10 -: 16];\n"
        '  // @patch-stmt {"id":"__InlinePartSel__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  assign b = in1[{sel1, 5'h8 * 5'h2} +: 16];\n"
        " */\n"
        "  assign b = in1[sel1 +: 5'h8 * 5'h2];\n"
        '  // @patch-stmt {"id":"__InlinePartSel__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  assign c = in1[{5'h8 * 5'h2 + 5'h4, 5'h10} -: 16];\n"
        " */\n"
        "  assign c = in1[5'h8 * 5'h2 + 5'h4 -: 5'h10];\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__InlinePartSel__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    d = in2[{sel2, N * 32'h2} +: 16];\n"
        " */\n"
        "    d = in2[sel2 +: N * 2];\n"
        '    // @patch-stmt {"id":"__InlinePartSel__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    e = in2[{sel2 - 5'h10, 32'h8 * 32'h2} -: 16];\n"
        " */\n"
        "    e = in2[sel2 - 5'h10 -: 8 * 2];\n"
        "  end // always_comb\n"
    )

    def test_inline_part_sel(self):
        self.translate(self.InlinePartSel(), self.SV_inline)

    # Spilled RHS part-select expressions in connections
    #
    class SpilledPartSelConn(PartSelRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(16)

            # [var, -int]: no patch
            s.a @= s.in1[s.sel1 + 16, -16]
            # [var, bits]
            s.b @= s.in1[s.sel1, b5(8) * 2] + s.a
            # [bits, bits, DESC]
            s.c @= s.in1[b5(8) * 2 + 4, b5(16), DESC] - s.b
            # [var, forced_i32]
            s.d @= s.c & s.in2[s.sel2, N * 2]
            # [var, b32, TRUE]
            s.e @= s.d | s.in2[s.sel2 + 8 * 2, b32(8) * 2, TRUE]

    SV_spilled_conn = (
        "  assign a = in1[sel1 - 5'h10 -: 16];\n"
        '  // @patch-stmt {"id":"__SpilledPartSelConn__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledPartSelConn__T1 = "
        "in1[{sel1, 5'h8 * 5'h2} +: 16];\n"
        "  assign b = __SpilledPartSelConn__T1 + a;\n"
        " */\n"
        "  assign b = in1[sel1 +: 5'h8 * 5'h2] + a;\n"
        '  // @patch-stmt {"id":"__SpilledPartSelConn__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledPartSelConn__T2 = "
        "in1[{5'h8 * 5'h2 + 5'h4, 5'h10} -: 16];\n"
        "  assign c = __SpilledPartSelConn__T2 - b;\n"
        " */\n"
        "  assign c = in1[5'h8 * 5'h2 + 5'h4 -: 5'h10] - b;\n"
        '  // @patch-stmt {"id":"__SpilledPartSelConn__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledPartSelConn__T3 = "
        "in2[{sel2, N * 32'h2} +: 16];\n"
        "  assign d = c & __SpilledPartSelConn__T3;\n"
        " */\n"
        "  assign d = c & in2[sel2 +: N * 2];\n"
        '  // @patch-stmt {"id":"__SpilledPartSelConn__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledPartSelConn__T4 = "
        "in2[{sel2 - 5'h10, 32'h8 * 32'h2} -: 16];\n"
        "  assign e = d | __SpilledPartSelConn__T4;\n"
        " */\n"
        "  assign e = d | in2[sel2 - 5'h10 -: 8 * 2];\n"
    )

    def test_spilled_part_sel_conn(self):
        self.translate(self.SpilledPartSelConn(), self.SV_spilled_conn)

    # Spilled RHS part-select expressions in a behavioral block
    #
    class SpilledPartSelComb(PartSelRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(16)

        @comb
        def update(s):
            # [var, -int]: no patch
            s.a /= s.in1[s.sel1 + 16, -16]
            # [var, bits]
            s.b /= s.in1[s.sel1, b5(8) * 2] + s.a
            # [bits, bits, DESC]
            s.c /= s.in1[b5(8) * 2 + 4, b5(16), DESC] - s.b
            # [var, forced_i32]
            s.d /= s.c & s.in2[s.sel2, N * 2]
            # [var, b32, TRUE]
            s.e /= s.d | s.in2[s.sel2 + 8 * 2, b32(8) * 2, TRUE]

    SV_spilled_comb = (
        "  // @comb update()\n"
        "/*   wire       [15:0] __SpilledPartSelComb__T1 = "
        "in1[{sel1, 5'h8 * 5'h2} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledPartSelComb__T2 = "
        "in1[{5'h8 * 5'h2 + 5'h4, 5'h10} -: 16]; */\n"
        "/*   wire       [15:0] __SpilledPartSelComb__T3 = "
        "in2[{sel2, N * 32'h2} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledPartSelComb__T4 = "
        "in2[{sel2 - 5'h10, 32'h8 * 32'h2} -: 16]; */\n"
        "  always_comb begin\n"
        "    a = in1[sel1 - 5'h10 -: 16];\n"
        '    // @patch-stmt {"id":"__SpilledPartSelComb__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    b = __SpilledPartSelComb__T1 + a;\n"
        " */\n"
        "    b = in1[sel1 +: 5'h8 * 5'h2] + a;\n"
        '    // @patch-stmt {"id":"__SpilledPartSelComb__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    c = __SpilledPartSelComb__T2 - b;\n"
        " */\n"
        "    c = in1[5'h8 * 5'h2 + 5'h4 -: 5'h10] - b;\n"
        '    // @patch-stmt {"id":"__SpilledPartSelComb__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    d = c & __SpilledPartSelComb__T3;\n"
        " */\n"
        "    d = c & in2[sel2 +: N * 2];\n"
        '    // @patch-stmt {"id":"__SpilledPartSelComb__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    e = d | __SpilledPartSelComb__T4;\n"
        " */\n"
        "    e = d | in2[sel2 - 5'h10 -: 8 * 2];\n"
        "  end // always_comb\n"
    )

    def test_spilled_part_sel_comb(self):
        self.translate(self.SpilledPartSelComb(), self.SV_spilled_comb)


# Test patching multiple part-selects on the RHS of an assignment.
class TestMultiPartSelRHS(BaseTestCase):
    class PartSelRHS(RawModule):
        @build
        def port(s):
            s.in1 = Input(32)
            s.in2 = Input(32)
            s.sel1 = Input(5)
            s.sel2 = Input(5)
            s.out = Output(32)
            s.out @= s.in1 + s.in2

    # Multiple spilled RHS part-select expressions in a single connection
    #
    class SpilledPartSelConn(PartSelRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)

            # [var, bits], [var, -int] (no patch)
            s.a @= s.in1[s.sel1, b5(8) * 2] + s.in1[s.sel1 + 16, -16]
            # [var, forced_i32], [var, b32, TRUE]
            s.b @= s.in2[s.sel2, N * 2] & s.in2[s.sel2 + 16, b32(8) * 2, TRUE]
            # [bits, bits, DESC]， [var, b32]
            s.c @= s.in1[b5(8) * 2, b5(16), DESC] - s.in2[s.sel2, b32(8) * 2]

    SV_spilled_conn = (
        '  // @patch-stmt {"id":"__SpilledPartSelConn__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledPartSelConn__T1 = "
        "in1[{sel1, 5'h8 * 5'h2} +: 16];\n"
        "  assign a = __SpilledPartSelConn__T1 + in1[sel1 - 5'h10 -: 16];\n"
        " */\n"
        "  assign a = in1[sel1 +: 5'h8 * 5'h2] + in1[sel1 - 5'h10 -: 16];\n"
        '  // @patch-stmt {"id":"__SpilledPartSelConn__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__SpilledPartSelConn__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledPartSelConn__T2 = "
        "in2[{sel2, N * 32'h2} +: 16];\n"
        "  wire       [15:0] __SpilledPartSelConn__T3 = "
        "in2[{sel2 - 5'h10, 32'h8 * 32'h2} -: 16];\n"
        "  assign b = __SpilledPartSelConn__T2 & __SpilledPartSelConn__T3;\n"
        " */\n"
        "  assign b = in2[sel2 +: N * 2] & in2[sel2 - 5'h10 -: 8 * 2];\n"
        '  // @patch-stmt {"id":"__SpilledPartSelConn__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__SpilledPartSelConn__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledPartSelConn__T4 = "
        "in1[{5'h8 * 5'h2, 5'h10} -: 16];\n"
        "  wire       [15:0] __SpilledPartSelConn__T5 = "
        "in2[{sel2, 32'h8 * 32'h2} +: 16];\n"
        "  assign c = __SpilledPartSelConn__T4 - __SpilledPartSelConn__T5;\n"
        " */\n"
        "  assign c = in1[5'h8 * 5'h2 -: 5'h10] - in2[sel2 +: 8 * 2];\n"
    )

    def test_spilled_part_sel_conn(self):
        self.translate(self.SpilledPartSelConn(), self.SV_spilled_conn)

    # Spilled RHS part-select expressions in a single statement
    #
    class SpilledPartSelComb(PartSelRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)

        @comb
        def update(s):
            # [var, bits], [var, -int] (no patch)
            s.a /= s.in1[s.sel1, b5(8) * 2] + s.in1[s.sel1 + 16, -16]
            # [var, forced_i32], [var, b32, TRUE]
            s.b /= s.in2[s.sel2, N * 2] & s.in2[s.sel2 + 16, b32(8) * 2, TRUE]
            # [bits, bits, DESC]， [var, b32]
            s.c /= s.in1[b5(8) * 2, b5(16), DESC] - s.in2[s.sel2, b32(8) * 2]

    SV_spilled_comb = (
        "  // @comb update()\n"
        "/*   wire       [15:0] __SpilledPartSelComb__T1 = "
        "in1[{sel1, 5'h8 * 5'h2} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledPartSelComb__T2 = "
        "in2[{sel2, N * 32'h2} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledPartSelComb__T3 = "
        "in2[{sel2 - 5'h10, 32'h8 * 32'h2} -: 16]; */\n"
        "/*   wire       [15:0] __SpilledPartSelComb__T4 = "
        "in1[{5'h8 * 5'h2, 5'h10} -: 16]; */\n"
        "/*   wire       [15:0] __SpilledPartSelComb__T5 = "
        "in2[{sel2, 32'h8 * 32'h2} +: 16]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__SpilledPartSelComb__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    a = __SpilledPartSelComb__T1 + in1[sel1 - 5'h10 -: 16];\n"
        " */\n"
        "    a = in1[sel1 +: 5'h8 * 5'h2] + in1[sel1 - 5'h10 -: 16];\n"
        '    // @patch-stmt {"id":"__SpilledPartSelComb__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__SpilledPartSelComb__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    b = __SpilledPartSelComb__T2 & __SpilledPartSelComb__T3;\n"
        " */\n"
        "    b = in2[sel2 +: N * 2] & in2[sel2 - 5'h10 -: 8 * 2];\n"
        '    // @patch-stmt {"id":"__SpilledPartSelComb__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__SpilledPartSelComb__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    c = __SpilledPartSelComb__T4 - __SpilledPartSelComb__T5;\n"
        " */\n"
        "    c = in1[5'h8 * 5'h2 -: 5'h10] - in2[sel2 +: 8 * 2];\n"
        "  end // always_comb\n"
    )

    def test_spilled_part_sel_comb(self):
        self.translate(self.SpilledPartSelComb(), self.SV_spilled_comb)

    # Spilled RHS part-select expressions with duplicate selectors
    #
    class SpilledSamePartSel(PartSelRHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(16)

            # [var, -int]: no patch
            s.a @= s.in1[s.sel1 + 16, -16] + s.in1[s.sel1 + 16, -16]
            # [var, bits]
            s.b @= s.in1[s.sel1, b5(8) * 2] - s.in1[s.sel1, b5(8) * 2]
            # [bits, bits, DESC]
            s.c @= (
                s.in1[b5(8) * 2 + 4, b5(16), DESC]
                & s.in1[b5(8) * 2 + 4, b5(16), DESC]
            )

        @comb
        def update(s):
            # [var, forced_i32]
            s.d /= s.in2[s.sel2, N * 2] | s.in2[s.sel2, N * 2]
            # [var, b32, TRUE]
            s.e /= (
                s.in2[s.sel2 + 8 * 2, b32(8) * 2, TRUE]
                ^ s.in2[s.sel2 + 8 * 2, b32(8) * 2, TRUE]
            )

    SV_same_part_sel = (
        "  assign a = in1[sel1 - 5'h10 -: 16] + in1[sel1 - 5'h10 -: 16];\n"
        '  // @patch-stmt {"id":"__SpilledSamePartSel__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__SpilledSamePartSel__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSamePartSel__T1 = "
        "in1[{sel1, 5'h8 * 5'h2} +: 16];\n"
        "  wire       [15:0] __SpilledSamePartSel__T2 = "
        "in1[{sel1, 5'h8 * 5'h2} +: 16];\n"
        "  assign b = __SpilledSamePartSel__T1 - __SpilledSamePartSel__T2;\n"
        " */\n"
        "  assign b = in1[sel1 +: 5'h8 * 5'h2] - in1[sel1 +: 5'h8 * 5'h2];\n"
        '  // @patch-stmt {"id":"__SpilledSamePartSel__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__SpilledSamePartSel__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __SpilledSamePartSel__T3 = "
        "in1[{5'h8 * 5'h2 + 5'h4, 5'h10} -: 16];\n"
        "  wire       [15:0] __SpilledSamePartSel__T4 = "
        "in1[{5'h8 * 5'h2 + 5'h4, 5'h10} -: 16];\n"
        "  assign c = __SpilledSamePartSel__T3 & __SpilledSamePartSel__T4;\n"
        " */\n"
        "  assign c = in1[5'h8 * 5'h2 + 5'h4 -: 5'h10] "
        "& in1[5'h8 * 5'h2 + 5'h4 -: 5'h10];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [15:0] __SpilledSamePartSel__T5 = "
        "in2[{sel2, N * 32'h2} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSamePartSel__T6 = "
        "in2[{sel2, N * 32'h2} +: 16]; */\n"
        "/*   wire       [15:0] __SpilledSamePartSel__T7 = "
        "in2[{sel2 - 5'h10, 32'h8 * 32'h2} -: 16]; */\n"
        "/*   wire       [15:0] __SpilledSamePartSel__T8 = "
        "in2[{sel2 - 5'h10, 32'h8 * 32'h2} -: 16]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__SpilledSamePartSel__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__SpilledSamePartSel__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    d = __SpilledSamePartSel__T5 | __SpilledSamePartSel__T6;\n"
        " */\n"
        "    d = in2[sel2 +: N * 2] | in2[sel2 +: N * 2];\n"
        '    // @patch-stmt {"id":"__SpilledSamePartSel__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__SpilledSamePartSel__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    e = __SpilledSamePartSel__T7 ^ __SpilledSamePartSel__T8;\n"
        " */\n"
        "    e = in2[sel2 - 5'h10 -: 8 * 2] ^ in2[sel2 - 5'h10 -: 8 * 2];\n"
        "  end // always_comb\n"
    )

    def test_spilled_same_part_sel(self):
        self.translate(self.SpilledSamePartSel(), self.SV_same_part_sel)


# Test patching a part-select on the LHS of an assignment.
class TestPartSelLHS(BaseTestCase):
    class PartSelLHS(RawModule):
        @build
        def port(s):
            s.in1 = Input(32)
            s.in2 = Input(32)
            s.sel1 = Input(4)
            s.sel2 = Input(4)
            s.out = Output(32)

    # Only LHS part-select expressions with patching
    #
    class OnlyLHS(PartSelLHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

            # [forced_i32, -int]: no patch
            s.out[N * 2 - 1, -16] @= s.a + s.b
            # [forced_i32, forced_i32, DESC]
            s.out[N * 4 - 1, N * 2, DESC] @= s.c & s.d

        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # [var, bits]
            s.a[s.sel1, b4(4) * 2 + 1] /= -1
            # [bits, bits, DESC]
            s.b[b4(4) * 2 - 1, b5(4) * 2, DESC] /= -1
            # [var, forced_i32]
            s.c[s.sel2, N + 2] /= -1
            # [var, b32, TRUE]
            s.d[s.sel2 + 2, b32(4) * 2, TRUE] /= -1

    SV_only_lhs = (
        "  assign __out[N * 2 - 1 -: 16] = a + b;\n"
        '  // @patch-stmt {"id":"__OnlyLHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        "/*\n"
        "  assign __out[{N * 32'h4 - 32'h1, N * 32'h2} -: 16] = c & d;\n"
        " */\n"
        "  assign __out[N * 4 - 1 -: N * 2] = c & d;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = 16'h0;\n"
        "    b = 16'h0;\n"
        "    c = 16'h0;\n"
        "    d = 16'h0;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 9\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        "/*\n"
        "    a[{sel1, 4'h4 * 4'h2 + 4'h1} +: 9] = 9'h1FF;\n"
        " */\n"
        "    a[sel1 +: 4'h4 * 4'h2 + 4'h1] = 9'h1FF;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        "/*\n"
        "    b[{4'h4 * 4'h2 - 4'h1, 5'h4 * 5'h2} -: 8] = 8'hFF;\n"
        " */\n"
        "    b[4'h4 * 4'h2 - 4'h1 -: 5'h4 * 5'h2] = 8'hFF;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 10\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        "/*\n"
        "    c[{sel2, N + 32'h2} +: 10] = 10'h3FF;\n"
        " */\n"
        "    c[sel2 +: N + 2] = 10'h3FF;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        "/*\n"
        "    d[{sel2 + 4'h2, 32'h4 * 32'h2} -: 8] = 8'hFF;\n"
        " */\n"
        "    d[sel2 + 4'h2 -: 4 * 2] = 8'hFF;\n"
        "  end // always_comb\n"
    )

    def test_only_lhs(self):
        self.translate(self.OnlyLHS(), self.SV_only_lhs)

    # LHS and inline RHS part-select expressions without spill wires
    #
    class LHSInlineRHS(PartSelLHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

            # [forced_i32, -int]: no patch
            s.out[N * 2 - 1, -16] @= s.in1[N, 16]
            # [forced_i32, forced_i32, DESC]
            s.out[N * 4 - 1, N * 2, DESC] @= s.in2[N * 2, N * 2]

        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # [var, bits]
            s.a[s.sel1, b4(4) * 2 + 1] /= s.in1[s.sel1, b4(4) * 2 + 1]
            # [bits, bits, DESC]
            s.b[b4(4) * 2 - 1, b5(4) * 2, DESC] /= s.in1[
                b4(4) * 2 - 1, b5(4) * 2, DESC
            ]
            # [var, forced_i32]
            s.c[s.sel2, N + 2] /= s.in2[s.sel2, N + 2]
            # [var, b32, TRUE]
            s.d[s.sel2 + 2, b32(4) * 2, TRUE] /= s.in2[
                s.sel2 + 2, b32(4) * 2, TRUE
            ]

    SV_lhs_inline_rhs = (
        "  assign __out[N * 2 - 1 -: 16] = in1[N +: 16];\n"
        '  // @patch-stmt {"id":"__LHSInlineRHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '  // @patch-stmt {"id":"__LHSInlineRHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  assign __out[{N * 32'h4 - 32'h1, N * 32'h2} -: 16] = "
        "in2[{N * 32'h2, N * 32'h2} +: 16];\n"
        " */\n"
        "  assign __out[N * 4 - 1 -: N * 2] = in2[N * 2 +: N * 2];\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = 16'h0;\n"
        "    b = 16'h0;\n"
        "    c = 16'h0;\n"
        "    d = 16'h0;\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 9\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 9\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    a[{sel1, 4'h4 * 4'h2 + 4'h1} +: 9] = "
        "in1[{sel1, 4'h4 * 4'h2 + 4'h1} +: 9];\n"
        " */\n"
        "    a[sel1 +: 4'h4 * 4'h2 + 4'h1] = "
        "in1[sel1 +: 4'h4 * 4'h2 + 4'h1];\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    b[{4'h4 * 4'h2 - 4'h1, 5'h4 * 5'h2} -: 8] =\n"
        "      in1[{4'h4 * 4'h2 - 4'h1, 5'h4 * 5'h2} -: 8];\n"
        " */\n"
        "    b[4'h4 * 4'h2 - 4'h1 -: 5'h4 * 5'h2] =\n"
        "      in1[4'h4 * 4'h2 - 4'h1 -: 5'h4 * 5'h2];\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 10\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 10\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    c[{sel2, N + 32'h2} +: 10] = in2[{sel2, N + 32'h2} +: 10];\n"
        " */\n"
        "    c[sel2 +: N + 2] = in2[sel2 +: N + 2];\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T9",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T10",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    d[{sel2 + 4'h2, 32'h4 * 32'h2} -: 8] = "
        "in2[{sel2 + 4'h2, 32'h4 * 32'h2} -: 8];\n"
        " */\n"
        "    d[sel2 + 4'h2 -: 4 * 2] = in2[sel2 + 4'h2 -: 4 * 2];\n"
        "  end // always_comb\n"
    )

    def test_lhs_inline_rhs(self):
        self.translate(self.LHSInlineRHS(), self.SV_lhs_inline_rhs)

    # LHS and spilled RHS part-select expressions
    #
    class LHSSpilledRHS(PartSelLHS):
        @build
        def build_all(s):
            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

            # [forced_i32, -int]: no patch
            s.out[N * 2 - 1, -16] @= s.in1[N, 16] + s.in2[16:]
            # [forced_i32, forced_i32, DESC]
            s.out[N * 4 - 1, N * 2, DESC] @= (
                s.in1[s.sel1, b5(16)] & s.in2[N * 2, N * 2]
            )

        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # [var, bits]
            s.a[s.sel1, b4(4) * 2 + 1] /= (
                s.in1[s.sel1, b4(4) * 2 + 1] + s.in2[s.sel2, b4(9)]
            )
            # [bits, bits]
            s.b[b4(4) * 2 - 1, b5(4) * 2, DESC] /= (
                s.in1[0, b5(4) * 2] & s.in2[s.in2.W - 1, b5(4) * 2, DESC]
            )
            # [var, forced_i32]
            # FIXME: s.in1.W is a constant, out of range
            s.c[s.sel2, N + 2] /= (
                s.in1[s.in1.W - 1, N + 2, TRUE] + s.in2[s.sel2, N + 2]
            )
            # [var, b32, TRUE]
            s.d[s.sel2 + 2, b32(4) * 2, TRUE] /= (
                s.in1[s.sel1, b32(4) * b32(2)] ^ s.in2[s.sel2 + 2, b32(4) * 2]
            )

    SV_lhs_spilled_rhs = (
        "  assign __out[N * 2 - 1 -: 16] = in1[N +: 16] + in2[31:16];\n"
        '  // @patch-stmt {"id":"__LHSSpilledRHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '  // @patch-stmt {"id":"__LHSSpilledRHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__LHSSpilledRHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [15:0] __LHSSpilledRHS__T2 = "
        "in1[{sel1, 5'h10} +: 16];\n"
        "  wire       [15:0] __LHSSpilledRHS__T3 = "
        "in2[{N * 32'h2, N * 32'h2} +: 16];\n"
        "  assign __out[{N * 32'h4 - 32'h1, N * 32'h2} -: 16] =\n"
        "    __LHSSpilledRHS__T2 & __LHSSpilledRHS__T3;\n"
        " */\n"
        "  assign __out[N * 4 - 1 -: N * 2] =\n"
        "    in1[sel1 +: 5'h10] & in2[N * 2 +: N * 2];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [8:0]  __LHSSpilledRHS__T5 = "
        "in1[{sel1, 4'h4 * 4'h2 + 4'h1} +: 9]; */\n"
        "/*   wire       [8:0]  __LHSSpilledRHS__T6 = "
        "in2[{sel2, 4'h9} +: 9]; */\n"
        "/*   wire       [7:0]  __LHSSpilledRHS__T8 = "
        "in1[{32'h0, 5'h4 * 5'h2} +: 8]; */\n"
        "  reg        [31:0] _GEN;\n"
        "/*   wire       [7:0]  __LHSSpilledRHS__T9 = "
        "in2[{_GEN - 32'h1, 5'h4 * 5'h2} -: 8]; */\n"
        "  reg        [31:0] _GEN_0;\n"
        "/*   wire       [9:0]  __LHSSpilledRHS__T11 = "
        "in1[{_GEN_0 - 32'h1, N + 32'h2} -: 10]; */\n"
        "/*   wire       [9:0]  __LHSSpilledRHS__T12 = "
        "in2[{sel2, N + 32'h2} +: 10]; */\n"
        "/*   wire       [7:0]  __LHSSpilledRHS__T14 = "
        "in1[{sel1, 32'h4 * 32'h2} +: 8]; */\n"
        "/*   wire       [7:0]  __LHSSpilledRHS__T15 = "
        "in2[{sel2 + 4'h2, 32'h4 * 32'h2} +: 8]; */\n"
        "  always_comb begin\n"
        "    a = 16'h0;\n"
        "    b = 16'h0;\n"
        "    c = 16'h0;\n"
        "    d = 16'h0;\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 9\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 9\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 9\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    a[{sel1, 4'h4 * 4'h2 + 4'h1} +: 9] = __LHSSpilledRHS__T5 "
        "+ __LHSSpilledRHS__T6;\n"
        " */\n"
        "    a[sel1 +: 4'h4 * 4'h2 + 4'h1] = in1[sel1 +: 4'h4 * 4'h2 + 4'h1] "
        "+ in2[sel2 +: 4'h9];\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T9",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    _GEN = $bits(in2);\n"
        "    b[{4'h4 * 4'h2 - 4'h1, 5'h4 * 5'h2} -: 8] = __LHSSpilledRHS__T8 "
        "& __LHSSpilledRHS__T9;\n"
        " */\n"
        "    _GEN = $bits(in2);\n"
        "    b[4'h4 * 4'h2 - 4'h1 -: 5'h4 * 5'h2] = in1[0 +: 5'h4 * 5'h2] "
        "& in2[_GEN - 1 -: 5'h4 * 5'h2];\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T10",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 10\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T11",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 10\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T12",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 10\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    _GEN_0 = $bits(in1);\n"
        "    c[{sel2, N + 32'h2} +: 10] = __LHSSpilledRHS__T11 "
        "+ __LHSSpilledRHS__T12;\n"
        " */\n"
        "    _GEN_0 = $bits(in1);\n"
        "    c[sel2 +: N + 2] = "
        "in1[_GEN_0 - 1 -: N + 2] + in2[sel2 +: N + 2];\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T13",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T14",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T15",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    d[{sel2 + 4'h2, 32'h4 * 32'h2} -: 8] = __LHSSpilledRHS__T14 "
        "^ __LHSSpilledRHS__T15;\n"
        " */\n"
        "    d[sel2 + 4'h2 -: 4 * 2] = in1[sel1 +: 4 * 2] "
        "^ in2[sel2 + 4'h2 +: 4 * 2];\n"
        "  end // always_comb\n"
    )

    def test_lhs_spilled_rhs(self):
        self.translate(self.LHSSpilledRHS(), self.SV_lhs_spilled_rhs)

    # Non-blocking assignments to LHS part-selects with patching
    #
    class NBAssignLHS(Module):
        @build
        def port(s):
            s.reset = Input()
            s.in1 = Input(32)
            s.in2 = Input(32)
            s.sel1 = Input(4)
            s.sel2 = Input(4)
            s.out = Output(32)

            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

        @seq
        def update_ff(s):
            # [forced_i32, -int]: no patch
            s.out[N * 2 - 1, -16] <<= s.in1[N, 16]
            # [forced_i32, forced_i32, DESC]
            s.out[N * 4 - 1, N * 2, DESC] <<= s.in2[N * 2, N * 2]

            if s.reset:
                s.a <<= 0
                s.b <<= 0
                s.c <<= 0
                s.d <<= 0
            else:
                # [var, bits]
                s.a[s.sel1, b4(4) * 2 + 1] <<= s.in1[s.sel1, b4(4) * 2 + 1]
                # [bits, bits, DESC]
                s.b[b4(4) * 2 - 1, b5(4) * 2, DESC] <<= s.in1[
                    b4(4) * 2 - 1, b5(4) * 2, DESC
                ]
                # [var, forced_i32]
                s.c[s.sel2, N + 2] <<= s.in2[s.sel2, N + 2]
                # [var, b32, TRUE]
                s.d[s.sel2 + 2, b32(4) * 2, TRUE] <<= s.in2[
                    s.sel2 + 2, b32(4) * 2, TRUE
                ]

    SV_nb_assign_lhs = (
        "  // @seq update_ff()\n"
        "/*   wire       [8:0]  __NBAssignLHS__T4 = "
        "in1[{sel1, 4'h4 * 4'h2 + 4'h1} +: 9]; */\n"
        "/*   wire       [7:0]  __NBAssignLHS__T6 = "
        "in1[{4'h4 * 4'h2 - 4'h1, 5'h4 * 5'h2} -: 8]; */\n"
        "/*   wire       [9:0]  __NBAssignLHS__T8 = "
        "in2[{sel2, N + 32'h2} +: 10]; */\n"
        "/*   wire       [7:0]  __NBAssignLHS__T10 = "
        "in2[{sel2 + 4'h2, 32'h4 * 32'h2} -: 8]; */\n"
        "/*   wire       [15:0] __NBAssignLHS__T2 = "
        "in2[{N * 32'h2, N * 32'h2} +: 16]; */\n"
        "  always @(posedge clk) begin\n"
        "    __out[N * 2 - 1 -: 16] <= in1[N +: 16];\n"
        '    // @patch-stmt {"id":"__NBAssignLHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 16\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__NBAssignLHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    __out[{N * 32'h4 - 32'h1, N * 32'h2} -: 16] <= "
        "__NBAssignLHS__T2;\n"
        " */\n"
        "    __out[N * 4 - 1 -: N * 2] <= in2[N * 2 +: N * 2];\n"
        "    if (reset) begin\n"
        "      a <= 16'h0;\n"
        "      b <= 16'h0;\n"
        "      c <= 16'h0;\n"
        "      d <= 16'h0;\n"
        "    end\n"
        "    else begin\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 9\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 9\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "      a[{sel1, 4'h4 * 4'h2 + 4'h1} +: 9] <= __NBAssignLHS__T4;\n"
        " */\n"
        "      a[sel1 +: 4'h4 * 4'h2 + 4'h1] <= "
        "in1[sel1 +: 4'h4 * 4'h2 + 4'h1];\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "      b[{4'h4 * 4'h2 - 4'h1, 5'h4 * 5'h2} -: 8] <"
        "= __NBAssignLHS__T6;\n"
        " */\n"
        "      b[4'h4 * 4'h2 - 4'h1 -: 5'h4 * 5'h2] <= "
        "in1[4'h4 * 4'h2 - 4'h1 -: 5'h4 * 5'h2];\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 10\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 10\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "      c[{sel2, N + 32'h2} +: 10] <= __NBAssignLHS__T8;\n"
        " */\n"
        "      c[sel2 +: N + 2] <= in2[sel2 +: N + 2];\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T9",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\] (<?=)",'
        '"new":"[\\\\1 -: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T10",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 8\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "      d[{sel2 + 4'h2, 32'h4 * 32'h2} -: 8] <= __NBAssignLHS__T10;\n"
        " */\n"
        "      d[sel2 + 4'h2 -: 4 * 2] <= in2[sel2 + 4'h2 -: 4 * 2];\n"
        "    end\n"
        "  end // always @(posedge)\n"
    )

    def test_nb_assign_lhs(self):
        self.translate(self.NBAssignLHS(), self.SV_nb_assign_lhs)


# Test patching an part-select with nested index/slice/part-select expressions
class TestPartSelNested(BaseTestCase):
    class PartSelNested(Module):
        @build
        def ports(s):
            s.data = Input(32)
            s.addr = Input(16)
            s.sel = Input(4)
            s.out = Output(32)

            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)

    # Index in a part-select expression
    #
    class IndexInPartSel(PartSelNested):
        @build
        def build_all(s):
            # patch forced spilled inside & inline outside
            s.out[0, N * 2] @= s.data[s.addr[s.sel], N * 2]
            # patch spilled inside & inline outside, multi-line statement
            s.out[N * 2, N * 2] @= s.data[s.addr[s.sel + N] ^ 1, N * 2]

        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # patch spilled inside & spilled outside
            s.a /= s.data[s.addr[s.sel + 2], b5(16)] + N
            # long line of spill wire, indexing as base
            s.b /= s.data[s.addr[(s.sel << 1) + N], b5(8) * 2] - s.a
            # long line of spill wire, indexing expr as base
            s.c /= s.data[s.addr[s.sel] ^ s.addr[N], N * 2] ^ s.b
            # LHS & RHS
            s.d[s.addr[s.sel + 1], N] /= s.data[s.addr[s.sel + 1], N] | s.c[:N]

    SV_index_in_part_sel = (
        '  // @patch-stmt {"id":"__IndexInPartSel__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '  // @patch-stmt {"id":"__IndexInPartSel__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__IndexInPartSel__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire              __IndexInPartSel__T2 = addr[sel + 4'h0 +: 1];\n"
        "  assign __out[{32'h0, N * 32'h2} +: 16] = "
        "data[{__IndexInPartSel__T2, N * 32'h2} +: 16];\n"
        " */\n"
        "  assign __out[0 +: N * 2] = data[addr[sel] +: N * 2];\n"
        '  // @patch-stmt {"id":"__IndexInPartSel__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '  // @patch-stmt {"id":"__IndexInPartSel__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__IndexInPartSel__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire              __IndexInPartSel__T5 = "
        "addr[sel + N[3:0] + 4'h0 +: 1];\n"
        "  assign __out[{N * 32'h2, N * 32'h2} +: 16] =\n"
        "    data[{~__IndexInPartSel__T5, N * 32'h2} +: 16];\n"
        " */\n"
        "  assign __out[N * 2 +: N * 2] =\n"
        "    data[~addr[sel + N[3:0]] +: N * 2];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire              __IndexInPartSel__T7 = "
        "addr[sel + 4'h2 + 4'h0 +: 1]; */\n"
        "/*   wire       [15:0] __IndexInPartSel__T8 = "
        "data[{__IndexInPartSel__T7, 5'h10} +: 16]; */\n"
        "/*   wire              __IndexInPartSel__T9 = "
        "addr[(sel << {4'h1}) + N[3:0] + 4'h0 +: 1]; */\n"
        "/*\n"
        "  wire       [15:0] __IndexInPartSel__T10 =\n"
        "    data[{__IndexInPartSel__T9, 5'h8 * 5'h2} +: 16];\n"
        " */\n"
        "/*   wire              __IndexInPartSel__T11 = "
        "addr[sel + 4'h0 +: 1]; */\n"
        "/*   wire              __IndexInPartSel__T12 = "
        "addr[N + 32'h0 +: 1]; */\n"
        "/*\n"
        "  wire       [15:0] __IndexInPartSel__T13 =\n"
        "    data[{__IndexInPartSel__T11 ^ __IndexInPartSel__T12, "
        "N * 32'h2} +: 16];\n"
        " */\n"
        "/*   wire              __IndexInPartSel__T14 = "
        "addr[sel + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __IndexInPartSel__T16 = "
        "addr[sel + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire       [7:0]  __IndexInPartSel__T17 = "
        "data[{__IndexInPartSel__T16, N} +: 8]; */\n"
        "/*   wire       [7:0]  __IndexInPartSel__T18 = "
        "c[{32'h0, N - 32'h1} +: 8]; */\n"
        "  always_comb begin\n"
        "    a = 16'h0;\n"
        "    b = 16'h0;\n"
        "    c = 16'h0;\n"
        "    d = 16'h0;\n"
        '    // @patch-stmt {"id":"__IndexInPartSel__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__IndexInPartSel__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    a = __IndexInPartSel__T8 + N[15:0];\n"
        " */\n"
        "    a = data[addr[sel + 4'h2] +: 5'h10] + N[15:0];\n"
        '    // @patch-stmt {"id":"__IndexInPartSel__T9",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__IndexInPartSel__T10",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    b = __IndexInPartSel__T10 - a;\n"
        " */\n"
        "    b = data[addr[(sel << 1) + N[3:0]] +: 5'h8 * 5'h2] - a;\n"
        '    // @patch-stmt {"id":"__IndexInPartSel__T11",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__IndexInPartSel__T12",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__IndexInPartSel__T13",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    c = __IndexInPartSel__T13 ^ b;\n"
        " */\n"
        "    c = data[addr[sel] ^ addr[N] +: N * 2] ^ b;\n"
        '    // @patch-stmt {"id":"__IndexInPartSel__T14",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__IndexInPartSel__T15",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__IndexInPartSel__T16",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__IndexInPartSel__T17",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__IndexInPartSel__T18",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d[{__IndexInPartSel__T14, N} +: 8] = "
        "__IndexInPartSel__T17 | __IndexInPartSel__T18;\n"
        " */\n"
        "    d[addr[sel + 4'h1] +: N] = "
        "data[addr[sel + 4'h1] +: N] | c[N - 1 : 0];\n"
        "  end // always_comb\n"
    )

    def test_index_in_part_sel(self):
        self.translate(self.IndexInPartSel(), self.SV_index_in_part_sel)

    # Slice in a part-select expression
    #
    class SliceInPartSel(PartSelNested):
        @build
        def build_all(s):
            # patch spilled inside & inline outside
            s.out[0, N * 2] @= s.data[s.addr[: N - 3], N * 2]
            # patch spilled inside & inline outside, multi-line statement
            s.out[N * 2, N * 2] @= s.data[s.addr[N : N + 5] << 1, N * 2]

        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # patch spilled inside & spilled outside
            s.a /= s.data[s.addr[b4(0) : b4(5)], b5(16)] + N
            # long line of spill wire, slice as base
            s.b /= s.data[s.addr[N : N + 5], b5(8) * 2] - s.a
            # long line of spill wire, slice expr as base
            s.c /= s.data[s.addr[: b4(5)] ^ s.addr[N : N + 5], N * 2] ^ s.b
            # LHS & RHS
            s.d[s.addr[0 : b4(4)], N] /= s.data[s.addr[N : N + 5], N] | s.c[:N]

    SV_slice_in_part_sel = (
        '  // @patch-stmt {"id":"__SliceInPartSel__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '  // @patch-stmt {"id":"__SliceInPartSel__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__SliceInPartSel__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [4:0]  __SliceInPartSel__T2 = "
        "addr[{32'h0, N - 32'h3 - 32'h1} +: 5];\n"
        "  assign __out[{32'h0, N * 32'h2} +: 16] = "
        "data[{__SliceInPartSel__T2, N * 32'h2} +: 16];\n"
        " */\n"
        "  assign __out[0 +: N * 2] = data[addr[N - 3 - 1 : 0] +: N * 2];\n"
        '  // @patch-stmt {"id":"__SliceInPartSel__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '  // @patch-stmt {"id":"__SliceInPartSel__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__SliceInPartSel__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [4:0]  __SliceInPartSel__T5 = "
        "addr[{N, N + 32'h5 - 32'h1} +: 5];\n"
        "  assign __out[{N * 32'h2, N * 32'h2} +: 16] =\n"
        "    data[{__SliceInPartSel__T5 << {5'h1}, N * 32'h2} +: 16];\n"
        " */\n"
        "  assign __out[N * 2 +: N * 2] =\n"
        "    data[addr[N + 5 - 1 : N] << 1 +: N * 2];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [4:0]  __SliceInPartSel__T7 = "
        "addr[{4'h0, 4'h4} +: 5]; */\n"
        "/*   wire       [15:0] __SliceInPartSel__T8 = "
        "data[{__SliceInPartSel__T7, 5'h10} +: 16]; */\n"
        "/*   wire       [4:0]  __SliceInPartSel__T9 = "
        "addr[{N, N + 32'h5 - 32'h1} +: 5]; */\n"
        "/*\n"
        "  wire       [15:0] __SliceInPartSel__T10 =\n"
        "    data[{__SliceInPartSel__T9, 5'h8 * 5'h2} +: 16];\n"
        " */\n"
        "/*   wire       [4:0]  __SliceInPartSel__T11 = "
        "addr[{32'h0, 4'h4} +: 5]; */\n"
        "/*   wire       [4:0]  __SliceInPartSel__T12 = "
        "addr[{N, N + 32'h5 - 32'h1} +: 5]; */\n"
        "/*\n"
        "  wire       [15:0] __SliceInPartSel__T13 =\n"
        "    data[{__SliceInPartSel__T11 ^ __SliceInPartSel__T12, "
        "N * 32'h2} +: 16];\n"
        " */\n"
        "/*   wire       [3:0]  __SliceInPartSel__T14 = "
        "addr[{32'h0, 4'h3} +: 4]; */\n"
        "/*   wire       [4:0]  __SliceInPartSel__T16 = "
        "addr[{N, N + 32'h5 - 32'h1} +: 5]; */\n"
        "/*   wire       [7:0]  __SliceInPartSel__T17 = "
        "data[{__SliceInPartSel__T16, N} +: 8]; */\n"
        "/*   wire       [7:0]  __SliceInPartSel__T18 = "
        "c[{32'h0, N - 32'h1} +: 8]; */\n"
        "  always_comb begin\n"
        "    a = 16'h0;\n"
        "    b = 16'h0;\n"
        "    c = 16'h0;\n"
        "    d = 16'h0;\n"
        '    // @patch-stmt {"id":"__SliceInPartSel__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SliceInPartSel__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    a = __SliceInPartSel__T8 + N[15:0];\n"
        " */\n"
        "    a = data[addr[4'h4 : 4'h0] +: 5'h10] + N[15:0];\n"
        '    // @patch-stmt {"id":"__SliceInPartSel__T9",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SliceInPartSel__T10",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    b = __SliceInPartSel__T10 - a;\n"
        " */\n"
        "    b = data[addr[N + 5 - 1 : N] +: 5'h8 * 5'h2] - a;\n"
        '    // @patch-stmt {"id":"__SliceInPartSel__T11",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SliceInPartSel__T12",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SliceInPartSel__T13",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    c = __SliceInPartSel__T13 ^ b;\n"
        " */\n"
        "    c = data[addr[4'h4 : 0] ^ addr[N + 5 - 1 : N] +: N * 2] ^ b;\n"
        '    // @patch-stmt {"id":"__SliceInPartSel__T14",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SliceInPartSel__T15",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__SliceInPartSel__T16",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SliceInPartSel__T17",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__SliceInPartSel__T18",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d[{__SliceInPartSel__T14, N} +: 8] = "
        "__SliceInPartSel__T17 | __SliceInPartSel__T18;\n"
        " */\n"
        "    d[addr[4'h3 : 0] +: N] = "
        "data[addr[N + 5 - 1 : N] +: N] | c[N - 1 : 0];\n"
        "  end // always_comb\n"
    )

    def test_slice_in_part_sel(self):
        self.translate(self.SliceInPartSel(), self.SV_slice_in_part_sel)

    # Part-select in a part-select expression
    #
    class PartSelInPartSel(PartSelNested):
        @build
        def build_all(s):
            # patch spilled inside & inline outside
            s.out[:16] @= s.data[s.addr[0, N - 3], N * 2]
            # patch spilled inside & inline outside, multi-line statement
            s.out[N * 2, N * 2] @= s.data[s.addr[N, b4(4), DESC] << 1, N * 2]

        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # patch spilled inside & spilled outside
            s.a /= s.data[s.addr[s.sel, b4(4)], b5(16)] + N
            # long line of spill wire, part-select as base
            s.b /= s.data[s.addr[s.sel + 2, b4(4)], b5(8) * 2] - s.a
            # long line of spill wire, part-select expr as base
            s.c /= (
                s.data[s.addr[s.sel, b4(4)] ^ s.addr[s.sel, N - 4], N * 2]
                ^ s.b
            )
            # LHS & RHS
            s.d[s.addr[b4(0), N - 4], N] /= (
                s.data[s.addr[s.sel, b4(4)], N] | s.c[:N]
            )

    SV_part_sel_in_part_sel = (
        '  // @patch-stmt {"id":"__PartSelInPartSel__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\2:\\\\1] \\\\3","reason":"LHS slice"}\n'
        '  // @patch-stmt {"id":"__PartSelInPartSel__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__PartSelInPartSel__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [4:0]  __PartSelInPartSel__T2 = "
        "addr[{32'h0, N - 32'h3} +: 5];\n"
        "  assign __out[{32'h0, 32'hF} +: 16] = "
        "data[{__PartSelInPartSel__T2, N * 32'h2} +: 16];\n"
        " */\n"
        "  assign __out[15:0] = data[addr[0 +: N - 3] +: N * 2];\n"
        '  // @patch-stmt {"id":"__PartSelInPartSel__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '  // @patch-stmt {"id":"__PartSelInPartSel__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 4\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__PartSelInPartSel__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [3:0]  __PartSelInPartSel__T5 = "
        "addr[{N, 4'h4} -: 4];\n"
        "  assign __out[{N * 32'h2, N * 32'h2} +: 16] =\n"
        "    data[{__PartSelInPartSel__T5 << {4'h1}, N * 32'h2} +: 16];\n"
        " */\n"
        "  assign __out[N * 2 +: N * 2] =\n"
        "    data[addr[N -: 4'h4] << 1 +: N * 2];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [3:0]  __PartSelInPartSel__T7 = "
        "addr[{sel, 4'h4} +: 4]; */\n"
        "/*   wire       [15:0] __PartSelInPartSel__T8 = "
        "data[{__PartSelInPartSel__T7, 5'h10} +: 16]; */\n"
        "/*   wire       [3:0]  __PartSelInPartSel__T9 = "
        "addr[{sel + 4'h2, 4'h4} +: 4]; */\n"
        "/*\n"
        "  wire       [15:0] __PartSelInPartSel__T10 =\n"
        "    data[{__PartSelInPartSel__T9, 5'h8 * 5'h2} +: 16];\n"
        " */\n"
        "/*   wire       [3:0]  __PartSelInPartSel__T11 = "
        "addr[{sel, 4'h4} +: 4]; */\n"
        "/*   wire       [3:0]  __PartSelInPartSel__T12 = "
        "addr[{sel, N - 32'h4} +: 4]; */\n"
        "/*\n"
        "  wire       [15:0] __PartSelInPartSel__T13 =\n"
        "    data[{__PartSelInPartSel__T11 ^ __PartSelInPartSel__T12, "
        "N * 32'h2} +: 16];\n"
        " */\n"
        "/*   wire       [3:0]  __PartSelInPartSel__T14 = "
        "addr[{4'h0, N - 32'h4} +: 4]; */\n"
        "/*   wire       [3:0]  __PartSelInPartSel__T16 = "
        "addr[{sel, 4'h4} +: 4]; */\n"
        "/*   wire       [7:0]  __PartSelInPartSel__T17 = "
        "data[{__PartSelInPartSel__T16, N} +: 8]; */\n"
        "/*   wire       [7:0]  __PartSelInPartSel__T18 = "
        "c[{32'h0, N - 32'h1} +: 8]; */\n"
        "  always_comb begin\n"
        "    a = 16'h0;\n"
        "    b = 16'h0;\n"
        "    c = 16'h0;\n"
        "    d = 16'h0;\n"
        '    // @patch-stmt {"id":"__PartSelInPartSel__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInPartSel__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    a = __PartSelInPartSel__T8 + N[15:0];\n"
        " */\n"
        "    a = data[addr[sel +: 4'h4] +: 5'h10] + N[15:0];\n"
        '    // @patch-stmt {"id":"__PartSelInPartSel__T9",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInPartSel__T10",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    b = __PartSelInPartSel__T10 - a;\n"
        " */\n"
        "    b = data[addr[sel + 4'h2 +: 4'h4] +: 5'h8 * 5'h2] - a;\n"
        '    // @patch-stmt {"id":"__PartSelInPartSel__T11",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInPartSel__T12",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInPartSel__T13",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 16\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    c = __PartSelInPartSel__T13 ^ b;\n"
        " */\n"
        "    c = data[addr[sel +: 4'h4] ^ addr[sel +: N - 4] +: N * 2] ^ b;\n"
        '    // @patch-stmt {"id":"__PartSelInPartSel__T14",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInPartSel__T15",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\] (<?=)",'
        '"new":"[\\\\1 +: \\\\2] \\\\3","reason":"LHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInPartSel__T16",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInPartSel__T17",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInPartSel__T18",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 8\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        "/*\n"
        "    d[{__PartSelInPartSel__T14, N} +: 8] =\n"
        "      __PartSelInPartSel__T17 | __PartSelInPartSel__T18;\n"
        " */\n"
        "    d[addr[4'h0 +: N - 4] +: N] =\n"
        "      data[addr[sel +: 4'h4] +: N] | c[N - 1 : 0];\n"
        "  end // always_comb\n"
    )

    def test_part_sel_in_part_sel(self):
        self.translate(self.PartSelInPartSel(), self.SV_part_sel_in_part_sel)


# Test patching part-select expressions in a concatenation.
class TestPartSelInConcat(BaseTestCase):
    # In a RHS concatenation
    #
    class InConcatRHS(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(32)
            s.sel = Input(5)
            s.out = Output(16)

            s.a = Logic(16)
            s.b = Logic(16)
            s.out @= s.a | s.b

            s.a @= cat(
                s.in_[s.sel + 24, N - 4],
                s.in_[s.sel + 16, N - 4],
                s.in_[s.sel + 8, N - 4],
                s.in_[s.sel, N - 4],
            )

        @comb
        def update(s):
            s.b /= cat(
                s.in_[s.sel, N - 4, DESC],
                s.in_[s.sel + 8, N - 4, DESC],
                s.in_[s.sel + 16, N - 4, DESC],
                s.in_[s.sel + 24, N - 4, DESC],
            )

    SV_in_concat_rhs = (
        '  // @patch-stmt {"id":"__InConcatRHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__InConcatRHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__InConcatRHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__InConcatRHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "  wire       [3:0]  __InConcatRHS__T1 = "
        "in_[{sel - 5'h8, N - 32'h4} +: 4];\n"
        "  wire       [3:0]  __InConcatRHS__T2 = "
        "in_[{sel - 5'h10, N - 32'h4} +: 4];\n"
        "  wire       [3:0]  __InConcatRHS__T3 = "
        "in_[{sel + 5'h8, N - 32'h4} +: 4];\n"
        "  wire       [3:0]  __InConcatRHS__T4 = "
        "in_[{sel, N - 32'h4} +: 4];\n"
        "  assign a = {__InConcatRHS__T1, __InConcatRHS__T2, "
        "__InConcatRHS__T3, __InConcatRHS__T4};\n"
        " */\n"
        "  assign a = {in_[sel - 5'h8 +: N - 4], in_[sel - 5'h10 +: N - 4], "
        "in_[sel + 5'h8 +: N - 4], in_[sel +: N - 4]};\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [3:0]  __InConcatRHS__T5 = "
        "in_[{sel, N - 32'h4} -: 4]; */\n"
        "/*   wire       [3:0]  __InConcatRHS__T6 = "
        "in_[{sel + 5'h8, N - 32'h4} -: 4]; */\n"
        "/*   wire       [3:0]  __InConcatRHS__T7 = "
        "in_[{sel - 5'h10, N - 32'h4} -: 4]; */\n"
        "/*   wire       [3:0]  __InConcatRHS__T8 = "
        "in_[{sel - 5'h8, N - 32'h4} -: 4]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__InConcatRHS__T5",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 4\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__InConcatRHS__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 4\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__InConcatRHS__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 4\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__InConcatRHS__T8",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 4\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    b = {__InConcatRHS__T5, __InConcatRHS__T6, __InConcatRHS__T7, "
        "__InConcatRHS__T8};\n"
        " */\n"
        "    b = {in_[sel -: N - 4], in_[sel + 5'h8 -: N - 4], "
        "in_[sel - 5'h10 -: N - 4], in_[sel - 5'h8 -: N - 4]};\n"
        "  end // always_comb\n"
    )

    def test_in_concat_rhs(self):
        self.translate(self.InConcatRHS(), self.SV_in_concat_rhs)

    # In a LHS concatenation
    #
    class InConcatLHS(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(16)
            s.sel = Input(5)
            s.out = Output(32)

        @comb
        def update(s):
            s.out /= 0
            cat(
                s.out[s.sel + 24, N - 4],
                s.out[s.sel + 16, N - 4],
                s.out[s.sel + 8, N - 4],
                s.out[s.sel, N - 4],
            )[:] /= s.in_

    SV_in_concat_lhs = (
        "  // @comb update()\n"
        "/*   wire       [3:0]  __InConcatLHS__T1 = "
        "__out[{sel - 5'h8, N - 32'h4} +: 4]; */\n"
        "/*   wire       [3:0]  __InConcatLHS__T2 = "
        "__out[{sel - 5'h10, N - 32'h4} +: 4]; */\n"
        "/*   wire       [3:0]  __InConcatLHS__T3 = "
        "__out[{sel + 5'h8, N - 32'h4} +: 4]; */\n"
        "/*   wire       [3:0]  __InConcatLHS__T4 = "
        "__out[{sel, N - 32'h4} +: 4]; */\n"
        "  always_comb begin\n"
        "    __out = 32'h0;\n"
        '    // @patch-stmt {"id":"__InConcatLHS__T1",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__InConcatLHS__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__InConcatLHS__T3",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__InConcatLHS__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        "/*\n"
        "    {__InConcatLHS__T1, __InConcatLHS__T2, __InConcatLHS__T3, "
        "__InConcatLHS__T4} = in_;\n"
        " */\n"
        "    {__out[sel - 5'h8 +: N - 4], __out[sel - 5'h10 +: N - 4], "
        "__out[sel + 5'h8 +: N - 4], __out[sel +: N - 4]} = in_;\n"
        "  end // always_comb\n"
    )

    def test_in_concat_lhs(self):
        self.translate(self.InConcatLHS(), self.SV_in_concat_lhs)
