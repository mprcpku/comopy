# Tests for patching index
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


# Test patching a single index on the RHS of an assignment.
class TestSingleIndexRHS(BaseTestCase):
    class IndexRHS(RawModule):
        @build
        def ports(s):
            s.in_ = Input(16)
            s.sel = Input(4)
            s.out = Output()
            s.out @= s.in_.P

    # Inline RHS index expressions, without spill wires.
    #
    class InlineIndex(IndexRHS):
        @build
        def build_all(s):
            s.a = Logic()
            s.b = Logic()
            s.c = Logic()
            s.d = Logic()
            s.e = Logic()

            # [int]: no patch
            s.a @= s.in_[0]
            # [bits]: [bits +: 1] -> [bits]
            s.b @= s.in_[b4(1) * 2 + 1]
            # [var]: [var +: 1] -> [var]
            s.c @= s.in_[s.sel + 1]

        @comb
        def update(s):
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.d /= s.in_[N * 2 - 1]
            # [b32]: [b32 +: 1] -> [int]
            s.e /= s.in_[b32(8) + 2]

    SV_inline = (
        "  assign a = in_[0];\n"
        '  // @patch-stmt {"id":"__InlineIndex__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  assign b = in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1];\n"
        " */\n"
        "  assign b = in_[4'h1 * 4'h2 + 4'h1];\n"
        '  // @patch-stmt {"id":"__InlineIndex__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  assign c = in_[sel + 4'h1 + 4'h0 +: 1];\n"
        " */\n"
        "  assign c = in_[sel + 4'h1];\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__InlineIndex__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d = in_[N * 32'h2 - 32'h1 + 32'h0 +: 1];\n"
        " */\n"
        "    d = in_[N * 2 - 1];\n"
        '    // @patch-stmt {"id":"__InlineIndex__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    e = in_[32'h8 + 32'h2 + 32'h0 +: 1];\n"
        " */\n"
        "    e = in_[8 + 2];\n"
        "  end // always_comb\n"
    )

    def test_inline_index(self):
        self.translate(self.InlineIndex(), self.SV_inline)

    # Spilled RHS index expressions in connections
    #
    class SpilledIndexConn(IndexRHS):
        @build
        def build_all(s):
            s.a = Logic()
            s.b = Logic()
            s.c = Logic()
            s.d = Logic()
            s.e = Logic()

            # [int]: no patch
            s.a @= s.in_[0]
            # [bits]: [bits +: 1] -> [bits]
            s.b @= s.in_[b4(1) * 2 + 1] & s.a
            # [var]: [var +: 1] -> [var]
            s.c @= s.b | s.in_[s.sel + 1]
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.d @= s.in_[N * 2 - 1] + s.c
            # [b32]: [b32 +: 1] -> [int]
            s.e @= s.d == s.in_[b32(8) + 2]

    SV_spilled_conn = (
        "  assign a = in_[0];\n"
        '  // @patch-stmt {"id":"__SpilledIndexConn__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledIndexConn__T1 "
        "= in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1];\n"
        "  assign b = __SpilledIndexConn__T1 & a;\n"
        " */\n"
        "  assign b = in_[4'h1 * 4'h2 + 4'h1] & a;\n"
        '  // @patch-stmt {"id":"__SpilledIndexConn__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledIndexConn__T2 "
        "= in_[sel + 4'h1 + 4'h0 +: 1];\n"
        "  assign c = b | __SpilledIndexConn__T2;\n"
        " */\n"
        "  assign c = b | in_[sel + 4'h1];\n"
        '  // @patch-stmt {"id":"__SpilledIndexConn__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledIndexConn__T3 "
        "= in_[N * 32'h2 - 32'h1 + 32'h0 +: 1];\n"
        "  assign d = __SpilledIndexConn__T3 + c;\n"
        " */\n"
        "  assign d = in_[N * 2 - 1] + c;\n"
        '  // @patch-stmt {"id":"__SpilledIndexConn__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledIndexConn__T4 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1];\n"
        "  assign e = d == __SpilledIndexConn__T4;\n"
        " */\n"
        "  assign e = d == in_[8 + 2];\n"
    )

    def test_spilled_index_conn(self):
        self.translate(self.SpilledIndexConn(), self.SV_spilled_conn)

    # Spilled RHS index expressions in a behavioral block
    #
    class SpilledIndexComb(IndexRHS):
        @build
        def build_all(s):
            s.a = Logic()
            s.b = Logic()
            s.c = Logic()
            s.d = Logic()
            s.e = Logic()

        @comb
        def update(s):
            # [int]: no patch
            s.a /= s.in_[0]
            # [bits]: [bits +: 1] -> [bits]
            s.b /= s.in_[b4(1) * 2 + 1] & s.a
            # [var]: [var +: 1] -> [var]
            s.c /= s.b | s.in_[s.sel + 1]
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.d /= s.in_[N * 2 - 1] + s.c
            # [b32]: [b32 +: 1] -> [int]
            s.e /= s.d == s.in_[b32(8) + 2]

    SV_spilled_comb = (
        "  // @comb update()\n"
        "/*   wire              __SpilledIndexComb__T1 "
        "= in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndexComb__T2 "
        "= in_[sel + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndexComb__T3 "
        "= in_[N * 32'h2 - 32'h1 + 32'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndexComb__T4 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1]; */\n"
        "  always_comb begin\n"
        "    a = in_[0];\n"
        '    // @patch-stmt {"id":"__SpilledIndexComb__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    b = __SpilledIndexComb__T1 & a;\n"
        " */\n"
        "    b = in_[4'h1 * 4'h2 + 4'h1] & a;\n"
        '    // @patch-stmt {"id":"__SpilledIndexComb__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c = b | __SpilledIndexComb__T2;\n"
        " */\n"
        "    c = b | in_[sel + 4'h1];\n"
        '    // @patch-stmt {"id":"__SpilledIndexComb__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d = __SpilledIndexComb__T3 + c;\n"
        " */\n"
        "    d = in_[N * 2 - 1] + c;\n"
        '    // @patch-stmt {"id":"__SpilledIndexComb__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    e = d == __SpilledIndexComb__T4;\n"
        " */\n"
        "    e = d == in_[8 + 2];\n"
        "  end // always_comb\n"
    )

    def test_spilled_index_comb(self):
        self.translate(self.SpilledIndexComb(), self.SV_spilled_comb)

    # Forced spilling of simple RHS index expressions
    #
    class ForcedIndexSpill(IndexRHS):
        @build
        def build_all(s):
            s.a = Logic()
            s.b = Logic()
            s.c = Logic()
            s.d = Logic()

            # [bits]: [bits +: 1] -> [bits]
            s.a @= s.in_[b4(1) * 2 + 1] & s.in_[b4(1)]
            # [var]: [var +: 1] -> [var]
            s.b @= s.in_[s.sel] | s.in_[s.sel + 2]

        @comb
        def update(s):
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.c /= s.in_[N] ^ s.in_[N * 2 - 2]
            # [b32]: [b32 +: 1] -> [int]
            s.d /= s.in_[b32(8) + 2] == s.in_[b32(8)]

    SV_forced_spill = (
        '  // @patch-stmt {"id":"__ForcedIndexSpill__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__ForcedIndexSpill__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __ForcedIndexSpill__T1 "
        "= in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1];\n"
        "  wire              __ForcedIndexSpill__T2 "
        "= in_[4'h1 + 4'h0 +: 1];\n"
        "  assign a = __ForcedIndexSpill__T1 & __ForcedIndexSpill__T2;\n"
        " */\n"
        "  assign a = in_[4'h1 * 4'h2 + 4'h1] & in_[4'h1];\n"
        '  // @patch-stmt {"id":"__ForcedIndexSpill__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__ForcedIndexSpill__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __ForcedIndexSpill__T3 "
        "= in_[sel + 4'h0 +: 1];\n"
        "  wire              __ForcedIndexSpill__T4 "
        "= in_[sel + 4'h2 + 4'h0 +: 1];\n"
        "  assign b = __ForcedIndexSpill__T3 | __ForcedIndexSpill__T4;\n"
        " */\n"
        "  assign b = in_[sel] | in_[sel + 4'h2];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire              __ForcedIndexSpill__T5 "
        "= in_[N + 32'h0 +: 1]; */\n"
        "/*   wire              __ForcedIndexSpill__T6 "
        "= in_[N * 32'h2 - 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __ForcedIndexSpill__T7 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __ForcedIndexSpill__T8 "
        "= in_[32'h8 + 32'h0 +: 1]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__ForcedIndexSpill__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__ForcedIndexSpill__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c = __ForcedIndexSpill__T5 ^ __ForcedIndexSpill__T6;\n"
        " */\n"
        "    c = in_[N] ^ in_[N * 2 - 2];\n"
        '    // @patch-stmt {"id":"__ForcedIndexSpill__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__ForcedIndexSpill__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d = __ForcedIndexSpill__T7 == __ForcedIndexSpill__T8;\n"
        " */\n"
        "    d = in_[8 + 2] == in_[8];\n"
        "  end // always_comb\n"
    )

    def test_forced_index_spill(self):
        self.translate(self.ForcedIndexSpill(), self.SV_forced_spill)


# Test patching multiple indices on the RHS of an assignment.
class TestMultiIndicesRHS(BaseTestCase):
    class IndicesRHS(RawModule):
        @build
        def ports(s):
            s.in_ = Input(16)
            s.sel = Input(4)
            s.out = Output()
            s.out @= s.in_.P

    # Multiple spilled RHS index expressions in a single connection
    #
    class SpilledIndicesConn(IndicesRHS):
        @build
        def build_all(s):
            s.a = Logic()
            s.b = Logic()
            s.c = Logic()
            s.d = Logic()

            # [bits]: [bits +: 1] -> [bits]
            s.a @= s.in_[b4(1) * 2 + 1] & s.in_[b4(1) * 3 + 1]
            # [var]: [var +: 1] -> [var]
            s.b @= s.in_[s.sel + 1] | s.in_[s.sel + 2]
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.c @= s.in_[N * 2 - 1] ^ s.in_[N * 2 - 2]
            # [b32]: [b32 +: 1] -> [int]
            s.d @= s.in_[b32(8) + 2] == s.in_[b32(8) + 3]

    SV_spilled_conn = (
        "  // @build ports()\n"
        "  assign __out = ^in_;\n"
        "\n"
        "  // @build build_all()\n"
        '  // @patch-stmt {"id":"__SpilledIndicesConn__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__SpilledIndicesConn__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledIndicesConn__T1 "
        "= in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1];\n"
        "  wire              __SpilledIndicesConn__T2 "
        "= in_[4'h1 * 4'h3 + 4'h1 + 4'h0 +: 1];\n"
        "  assign a = __SpilledIndicesConn__T1 & __SpilledIndicesConn__T2;\n"
        " */\n"
        "  assign a = in_[4'h1 * 4'h2 + 4'h1] & in_[4'h1 * 4'h3 + 4'h1];\n"
        '  // @patch-stmt {"id":"__SpilledIndicesConn__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__SpilledIndicesConn__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledIndicesConn__T3 "
        "= in_[sel + 4'h1 + 4'h0 +: 1];\n"
        "  wire              __SpilledIndicesConn__T4 "
        "= in_[sel + 4'h2 + 4'h0 +: 1];\n"
        "  assign b = __SpilledIndicesConn__T3 | __SpilledIndicesConn__T4;\n"
        " */\n"
        "  assign b = in_[sel + 4'h1] | in_[sel + 4'h2];\n"
        '  // @patch-stmt {"id":"__SpilledIndicesConn__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__SpilledIndicesConn__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledIndicesConn__T5 "
        "= in_[N * 32'h2 - 32'h1 + 32'h0 +: 1];\n"
        "  wire              __SpilledIndicesConn__T6 "
        "= in_[N * 32'h2 - 32'h2 + 32'h0 +: 1];\n"
        "  assign c = __SpilledIndicesConn__T5 ^ __SpilledIndicesConn__T6;\n"
        " */\n"
        "  assign c = in_[N * 2 - 1] ^ in_[N * 2 - 2];\n"
        '  // @patch-stmt {"id":"__SpilledIndicesConn__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__SpilledIndicesConn__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledIndicesConn__T7 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1];\n"
        "  wire              __SpilledIndicesConn__T8 "
        "= in_[32'h8 + 32'h3 + 32'h0 +: 1];\n"
        "  assign d = __SpilledIndicesConn__T7 == __SpilledIndicesConn__T8;\n"
        " */\n"
        "  assign d = in_[8 + 2] == in_[8 + 3];\n"
    )

    def test_spilled_indices_conn(self):
        self.translate(self.SpilledIndicesConn(), self.SV_spilled_conn)

    # Multiple spilled RHS index expressions in a single statement
    #
    class SpilledIndicesComb(IndicesRHS):
        @build
        def build_all(s):
            s.a = Logic()
            s.b = Logic()
            s.c = Logic()
            s.d = Logic()

        @comb
        def update(s):
            # [bits]: [bits +: 1] -> [bits]
            s.a /= s.in_[b4(1) * 2 + 1] & s.in_[b4(1) * 3 + 1]
            # [var]: [var +: 1] -> [var]
            s.b /= s.in_[s.sel + 1] | s.in_[s.sel + 2]
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.c /= s.in_[N * 2 - 1] ^ s.in_[N * 2 - 2]
            # [b32]: [b32 +: 1] -> [int]
            s.d /= s.in_[b32(8) + 2] == s.in_[b32(8) + 3]

    SV_spilled_comb = (
        "  // @comb update()\n"
        "/*   wire              __SpilledIndicesComb__T1 "
        "= in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndicesComb__T2 "
        "= in_[4'h1 * 4'h3 + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndicesComb__T3 "
        "= in_[sel + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndicesComb__T4 "
        "= in_[sel + 4'h2 + 4'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndicesComb__T5 "
        "= in_[N * 32'h2 - 32'h1 + 32'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndicesComb__T6 "
        "= in_[N * 32'h2 - 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndicesComb__T7 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __SpilledIndicesComb__T8 "
        "= in_[32'h8 + 32'h3 + 32'h0 +: 1]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__SpilledIndicesComb__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__SpilledIndicesComb__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    a = __SpilledIndicesComb__T1 & __SpilledIndicesComb__T2;\n"
        " */\n"
        "    a = in_[4'h1 * 4'h2 + 4'h1] & in_[4'h1 * 4'h3 + 4'h1];\n"
        '    // @patch-stmt {"id":"__SpilledIndicesComb__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__SpilledIndicesComb__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    b = __SpilledIndicesComb__T3 | __SpilledIndicesComb__T4;\n"
        " */\n"
        "    b = in_[sel + 4'h1] | in_[sel + 4'h2];\n"
        '    // @patch-stmt {"id":"__SpilledIndicesComb__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__SpilledIndicesComb__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c = __SpilledIndicesComb__T5 ^ __SpilledIndicesComb__T6;\n"
        " */\n"
        "    c = in_[N * 2 - 1] ^ in_[N * 2 - 2];\n"
        '    // @patch-stmt {"id":"__SpilledIndicesComb__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__SpilledIndicesComb__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d = __SpilledIndicesComb__T7 == __SpilledIndicesComb__T8;\n"
        " */\n"
        "    d = in_[8 + 2] == in_[8 + 3];\n"
        "  end // always_comb\n"
    )

    def test_spilled_indices_comb(self):
        self.translate(self.SpilledIndicesComb(), self.SV_spilled_comb)

    # Spilled RHS index expressions with duplicate indices
    #
    class SpilledSameIndex(IndicesRHS):
        @build
        def build_all(s):
            s.a = Logic()
            s.b = Logic()
            s.c = Logic()
            s.d = Logic()

            # [bits]: [bits +: 1] -> [bits]
            s.a @= s.in_[b4(1) * 2 + 1] & s.in_[b4(1) * 2 + 1]
            # [var]: [var +: 1] -> [var]
            s.b @= s.in_[s.sel + 1] | s.in_[s.sel + 1]

        @comb
        def update(s):
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.c /= s.in_[N * 2 - 1] ^ s.in_[N * 2 - 1]
            # [b32]: [b32 +: 1] -> [int]
            s.d /= s.in_[b32(8) + 2] == s.in_[b32(8) + 2]

    SV_same_index = (
        "  // @build ports()\n"
        "  assign __out = ^in_;\n"
        "\n"
        "  // @build build_all()\n"
        '  // @patch-stmt {"id":"__SpilledSameIndex__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__SpilledSameIndex__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledSameIndex__T1 "
        "= in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1];\n"
        "  wire              __SpilledSameIndex__T2 "
        "= in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1];\n"
        "  assign a = __SpilledSameIndex__T1 & __SpilledSameIndex__T2;\n"
        " */\n"
        "  assign a = in_[4'h1 * 4'h2 + 4'h1] & in_[4'h1 * 4'h2 + 4'h1];\n"
        '  // @patch-stmt {"id":"__SpilledSameIndex__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__SpilledSameIndex__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __SpilledSameIndex__T3 "
        "= in_[sel + 4'h1 + 4'h0 +: 1];\n"
        "  wire              __SpilledSameIndex__T4 "
        "= in_[sel + 4'h1 + 4'h0 +: 1];\n"
        "  assign b = __SpilledSameIndex__T3 | __SpilledSameIndex__T4;\n"
        " */\n"
        "  assign b = in_[sel + 4'h1] | in_[sel + 4'h1];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire              __SpilledSameIndex__T5 "
        "= in_[N * 32'h2 - 32'h1 + 32'h0 +: 1]; */\n"
        "/*   wire              __SpilledSameIndex__T6 "
        "= in_[N * 32'h2 - 32'h1 + 32'h0 +: 1]; */\n"
        "/*   wire              __SpilledSameIndex__T7 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __SpilledSameIndex__T8 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__SpilledSameIndex__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__SpilledSameIndex__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c = __SpilledSameIndex__T5 ^ __SpilledSameIndex__T6;\n"
        " */\n"
        "    c = in_[N * 2 - 1] ^ in_[N * 2 - 1];\n"
        '    // @patch-stmt {"id":"__SpilledSameIndex__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__SpilledSameIndex__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d = __SpilledSameIndex__T7 == __SpilledSameIndex__T8;\n"
        " */\n"
        "    d = in_[8 + 2] == in_[8 + 2];\n"
        "  end // always_comb\n"
    )

    def test_spilled_same_index(self):
        self.translate(self.SpilledSameIndex(), self.SV_same_index)

    # Mix of spilled RHS indices and an index without patching
    #
    class MixNoPatchIndex(IndicesRHS):
        @build
        def build_all(s):
            s.a = Logic()
            s.b = Logic()
            s.c = Logic()
            s.d = Logic()

            # [bits]: [bits +: 1] -> [bits]
            s.a @= s.in_[b4(1) * 2 + 1] & s.in_[0] & s.in_[b4(1) * 2]
            # [var]: [var +: 1] -> [var]
            s.b @= s.in_[s.sel + 1] | s.in_[1] | s.in_[s.sel + 2]

        @comb
        def update(s):
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.c /= s.in_[N * 2 - 1] ^ s.in_[N + 1] ^ s.in_[2]
            # [b32]: [b32 +: 1] -> [int]
            s.d /= s.in_[b32(8) + 2] == (s.in_[b32(8) + 2] & s.in_[3])

    SV_mix_no_patch = (
        '  // @patch-stmt {"id":"__MixNoPatchIndex__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__MixNoPatchIndex__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __MixNoPatchIndex__T1 "
        "= in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1];\n"
        "  wire              __MixNoPatchIndex__T2 "
        "= in_[4'h1 * 4'h2 + 4'h0 +: 1];\n"
        "  assign a = __MixNoPatchIndex__T1 & in_[0] "
        "& __MixNoPatchIndex__T2;\n"
        " */\n"
        "  assign a = in_[4'h1 * 4'h2 + 4'h1] & in_[0] & in_[4'h1 * 4'h2];\n"
        '  // @patch-stmt {"id":"__MixNoPatchIndex__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__MixNoPatchIndex__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __MixNoPatchIndex__T3 "
        "= in_[sel + 4'h1 + 4'h0 +: 1];\n"
        "  wire              __MixNoPatchIndex__T4 "
        "= in_[sel + 4'h2 + 4'h0 +: 1];\n"
        "  assign b = __MixNoPatchIndex__T3 | in_[1] | "
        "__MixNoPatchIndex__T4;\n"
        " */\n"
        "  assign b = in_[sel + 4'h1] | in_[1] | in_[sel + 4'h2];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire              __MixNoPatchIndex__T5 "
        "= in_[N * 32'h2 - 32'h1 + 32'h0 +: 1]; */\n"
        "/*   wire              __MixNoPatchIndex__T6 "
        "= in_[N + 32'h1 + 32'h0 +: 1]; */\n"
        "/*   wire              __MixNoPatchIndex__T7 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __MixNoPatchIndex__T8 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__MixNoPatchIndex__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__MixNoPatchIndex__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c = __MixNoPatchIndex__T5 ^ __MixNoPatchIndex__T6 ^ in_[2];\n"
        " */\n"
        "    c = in_[N * 2 - 1] ^ in_[N + 1] ^ in_[2];\n"
        '    // @patch-stmt {"id":"__MixNoPatchIndex__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__MixNoPatchIndex__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d = __MixNoPatchIndex__T7 == (__MixNoPatchIndex__T8 & in_[3]);\n"
        " */\n"
        "    d = in_[8 + 2] == (in_[8 + 2] & in_[3]);\n"
        "  end // always_comb\n"
    )

    def test_mix_no_patch_index(self):
        self.translate(self.MixNoPatchIndex(), self.SV_mix_no_patch)


# Test patching an index on the LHS of an assignment.
class TestIndexLHS(BaseTestCase):
    class IndexLHS(RawModule):
        @build
        def ports(s):
            s.in_ = Input(16)
            s.sel = Input(4)
            s.out = Output(16)

            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.out @= s.a | s.b | s.c | s.d

    # Only LHS index expressions with patching
    #
    class OnlyLHS(IndexLHS):
        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # [bits]: [bits +: 1] -> [bits]
            s.a[b4(1) * 2 + 1] /= 1
            # [var]: [var +: 1] -> [var]
            s.b[s.sel + 1] /= 1
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.c[N] /= 1
            # [b32]: [b32 +: 1] -> [int]
            s.d[b32(8) + 2] /= 1

    SV_only_lhs = (
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    a = 16'h0;\n"
        "    b = 16'h0;\n"
        "    c = 16'h0;\n"
        "    d = 16'h0;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        "/*\n"
        "    a[4'h1 * 4'h2 + 4'h1 +: 1] = 1'h1;\n"
        " */\n"
        "    a[4'h1 * 4'h2 + 4'h1] = 1'h1;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        "/*\n"
        "    b[sel + 4'h1 +: 1] = 1'h1;\n"
        " */\n"
        "    b[sel + 4'h1] = 1'h1;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        "/*\n"
        "    c[N +: 1] = 1'h1;\n"
        " */\n"
        "    c[N] = 1'h1;\n"
        '    // @patch-stmt {"id":"__OnlyLHS__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        "/*\n"
        "    d[32'h8 + 32'h2 +: 1] = 1'h1;\n"
        " */\n"
        "    d[8 + 2] = 1'h1;\n"
        "  end // always_comb\n"
    )

    def test_only_lhs(self):
        self.translate(self.OnlyLHS(), self.SV_only_lhs)

    # LHS and inline RHS index expressions without spill wires
    #
    class LHSInlineRHS(IndexLHS):
        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # [bits]: [bits +: 1] -> [bits]
            s.a[b4(1) * 2 + 1] /= s.in_[b4(1) * 2 + 1]
            # [var]: [var +: 1] -> [var]
            s.b[s.sel + 1] /= s.in_[s.sel]
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.c[N] /= s.in_[N * 2 - 1]
            # [b32]: [b32 +: 1] -> [int]
            s.d[b32(8) + 2] /= s.in_[b32(8) + 2]

    SV_lhs_inline_rhs = (
        '    // @patch-stmt {"id":"__LHSInlineRHS__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    a[4'h1 * 4'h2 + 4'h1 +: 1] = "
        "in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1];\n"
        " */\n"
        "    a[4'h1 * 4'h2 + 4'h1] = in_[4'h1 * 4'h2 + 4'h1];\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    b[sel + 4'h1 +: 1] = in_[sel + 4'h0 +: 1];\n"
        " */\n"
        "    b[sel + 4'h1] = in_[sel];\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c[N +: 1] = in_[N * 32'h2 - 32'h1 + 32'h0 +: 1];\n"
        " */\n"
        "    c[N] = in_[N * 2 - 1];\n"
        '    // @patch-stmt {"id":"__LHSInlineRHS__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '    // @patch-stmt {"id":"__LHSInlineRHS__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d[32'h8 + 32'h2 +: 1] = in_[32'h8 + 32'h2 + 32'h0 +: 1];\n"
        " */\n"
        "    d[8 + 2] = in_[8 + 2];\n"
    )

    def test_lhs_inline_rhs(self):
        self.translate(self.LHSInlineRHS(), self.SV_lhs_inline_rhs)

    # LHS and spilled RHS index expressions
    #
    class LHSSpilledRHS(IndexLHS):
        @comb
        def update(s):
            s.a /= 0
            s.b /= 0
            s.c /= 0
            s.d /= 0

            # [bits]: [bits +: 1] -> [bits]
            s.a[b4(1) * 2 + 1] /= s.in_[b4(1) * 2 + 1] & s.in_[b4(1) * 2 + 2]
            # [var]: [var +: 1] -> [var]
            s.b[s.sel + 1] /= s.in_[s.sel + 1] | s.in_[s.sel]
            # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
            s.c[N] /= s.in_[N * 2 - 1] ^ s.in_[N * 2 - 2]
            # [b32]: [b32 +: 1] -> [int]
            s.d[b32(8) + 2] /= s.in_[b32(8) + 2] == s.in_[b32(8) + 3]

    SV_lhs_spilled_rhs = (
        "  // @comb update()\n"
        "/*   wire              __LHSSpilledRHS__T2 "
        "= in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __LHSSpilledRHS__T3 "
        "= in_[4'h1 * 4'h2 + 4'h2 + 4'h0 +: 1]; */\n"
        "/*   wire              __LHSSpilledRHS__T5 "
        "= in_[sel + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __LHSSpilledRHS__T6 "
        "= in_[sel + 4'h0 +: 1]; */\n"
        "/*   wire              __LHSSpilledRHS__T8 "
        "= in_[N * 32'h2 - 32'h1 + 32'h0 +: 1]; */\n"
        "/*   wire              __LHSSpilledRHS__T9 "
        "= in_[N * 32'h2 - 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __LHSSpilledRHS__T11 "
        "= in_[32'h8 + 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __LHSSpilledRHS__T12 "
        "= in_[32'h8 + 32'h3 + 32'h0 +: 1]; */\n"
        "  always_comb begin\n"
        "    a = 16'h0;\n"
        "    b = 16'h0;\n"
        "    c = 16'h0;\n"
        "    d = 16'h0;\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    a[4'h1 * 4'h2 + 4'h1 +: 1] = __LHSSpilledRHS__T2 & "
        "__LHSSpilledRHS__T3;\n"
        " */\n"
        "    a[4'h1 * 4'h2 + 4'h1] = in_[4'h1 * 4'h2 + 4'h1] & "
        "in_[4'h1 * 4'h2 + 4'h2];\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    b[sel + 4'h1 +: 1] = __LHSSpilledRHS__T5 | __LHSSpilledRHS__T6;\n"
        " */\n"
        "    b[sel + 4'h1] = in_[sel + 4'h1] | in_[sel];\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T9",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c[N +: 1] = __LHSSpilledRHS__T8 ^ __LHSSpilledRHS__T9;\n"
        " */\n"
        "    c[N] = in_[N * 2 - 1] ^ in_[N * 2 - 2];\n"
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T10",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T11",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__LHSSpilledRHS__T12",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d[32'h8 + 32'h2 +: 1] = __LHSSpilledRHS__T11 == "
        "__LHSSpilledRHS__T12;\n"
        " */\n"
        "    d[8 + 2] = in_[8 + 2] == in_[8 + 3];\n"
        "  end // always_comb\n"
    )

    def test_lhs_spilled_rhs(self):
        self.translate(self.LHSSpilledRHS(), self.SV_lhs_spilled_rhs)

    # Non-blocking assignments to LHS indices with patching
    #
    class NBAssignLHS(Module):
        @build
        def build_all(s):
            s.reset = Input()
            s.in_ = Input(16)
            s.sel = Input(4)
            s.out = Output(16)

            s.a = Logic(16)
            s.b = Logic(16)
            s.c = Logic(16)
            s.d = Logic(16)
            s.out @= s.a | s.b | s.c | s.d

        @seq
        def update_ff(s):
            if s.reset:
                s.a <<= 0
                s.b <<= 0
                s.c <<= 0
                s.d <<= 0
            else:
                # [bits]: [bits +: 1] -> [bits]
                s.a[b4(1) * 2 + 1] <<= (
                    s.in_[b4(1) * 2 + 1] & s.in_[b4(1) * 2 + 2]
                )
                # [var]: [var +: 1] -> [var]
                s.b[s.sel + 1] <<= s.in_[s.sel + 1] | s.in_[s.sel]
                # [forced_i32]: [forced_i32 +: 1] -> [forced_i32]
                s.c[N] <<= s.in_[N * 2 - 1] ^ s.in_[N * 2 - 2]
                # [b32]: [b32 +: 1] -> [int]
                s.d[b32(8) + 2] <<= s.in_[b32(8) + 2] == s.in_[b32(8) + 3]

    SV_nb_assign_lhs = (
        "  // @seq update_ff()\n"
        "/*   wire              __NBAssignLHS__T2 = "
        "in_[4'h1 * 4'h2 + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __NBAssignLHS__T3 = "
        "in_[4'h1 * 4'h2 + 4'h2 + 4'h0 +: 1]; */\n"
        "/*   wire              __NBAssignLHS__T5 = "
        "in_[sel + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire              __NBAssignLHS__T6 = "
        "in_[sel + 4'h0 +: 1]; */\n"
        "/*   wire              __NBAssignLHS__T8 = "
        "in_[N * 32'h2 - 32'h1 + 32'h0 +: 1]; */\n"
        "/*   wire              __NBAssignLHS__T9 = "
        "in_[N * 32'h2 - 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __NBAssignLHS__T11 = "
        "in_[32'h8 + 32'h2 + 32'h0 +: 1]; */\n"
        "/*   wire              __NBAssignLHS__T12 = "
        "in_[32'h8 + 32'h3 + 32'h0 +: 1]; */\n"
        "  always @(posedge clk) begin\n"
        "    if (reset) begin\n"
        "      a <= 16'h0;\n"
        "      b <= 16'h0;\n"
        "      c <= 16'h0;\n"
        "      d <= 16'h0;\n"
        "    end\n"
        "    else begin\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "      a[4'h1 * 4'h2 + 4'h1 +: 1] <= __NBAssignLHS__T2 & "
        "__NBAssignLHS__T3;\n"
        " */\n"
        "      a[4'h1 * 4'h2 + 4'h1] <= in_[4'h1 * 4'h2 + 4'h1] & "
        "in_[4'h1 * 4'h2 + 4'h2];\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "      b[sel + 4'h1 +: 1] <= __NBAssignLHS__T5 | "
        "__NBAssignLHS__T6;\n"
        " */\n"
        "      b[sel + 4'h1] <= in_[sel + 4'h1] | in_[sel];\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T9",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "      c[N +: 1] <= __NBAssignLHS__T8 ^ __NBAssignLHS__T9;\n"
        " */\n"
        "      c[N] <= in_[N * 2 - 1] ^ in_[N * 2 - 2];\n"
        '      // @patch-stmt {"id":"__NBAssignLHS__T10",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\] (<?=)","new":"[\\\\1] \\\\2",'
        '"reason":"LHS index"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T11",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '      // @patch-stmt {"id":"__NBAssignLHS__T12",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "      d[32'h8 + 32'h2 +: 1] <= __NBAssignLHS__T11 == "
        "__NBAssignLHS__T12;\n"
        " */\n"
        "      d[8 + 2] <= in_[8 + 2] == in_[8 + 3];\n"
        "    end\n"
        "  end // always @(posedge)\n"
    )

    def test_nb_assign_lhs(self):
        self.translate(self.NBAssignLHS(), self.SV_nb_assign_lhs)


# Test patching an index with nested index/slice/part-select expressions.
class TestIndexNested(BaseTestCase):
    class IndexNested(RawModule):
        @build
        def ports(s):
            s.data = Input(32)
            s.addr = Input(16)
            s.sel = Input(4)
            s.out = Output()

            s.a = Logic()
            s.b = Logic()
            s.c = Logic()
            s.d = Logic()
            s.out @= s.a | s.b | s.c | s.d

    # Index in an index expression
    #
    class IndexInIndex(IndexNested):
        @build
        def build_all(s):
            # patch forced spilled inside & inline outside
            s.a @= s.data[s.addr[s.sel]]
            # patch spilled inside & inline outside
            s.b @= s.data[s.addr[s.sel + N] ^ s.a]

        @comb
        def update(s):
            # patch spilled inside & spilled outside
            s.c /= s.data[s.addr[N + 4] & 1] + s.b
            # long line of spill wire
            s.d /= s.data[s.addr[s.sel + 4] | s.addr[b5(0) + b5(4)]] + s.c

    SV_index_in_index = (
        '  // @patch-stmt {"id":"__IndexInIndex__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__IndexInIndex__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __IndexInIndex__T1 = addr[sel + 4'h0 +: 1];\n"
        "  assign a = data[__IndexInIndex__T1 + 1'h0 +: 1];\n"
        " */\n"
        "  assign a = data[addr[sel]];\n"
        '  // @patch-stmt {"id":"__IndexInIndex__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__IndexInIndex__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire              __IndexInIndex__T3 = "
        "addr[sel + N[3:0] + 4'h0 +: 1];\n"
        "  assign b = data[(__IndexInIndex__T3 ^ a) + 1'h0 +: 1];\n"
        " */\n"
        "  assign b = data[(addr[sel + N[3:0]] ^ a)];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire              __IndexInIndex__T5 = "
        "addr[N + 32'h4 + 32'h0 +: 1]; */\n"
        "/*   wire              __IndexInIndex__T6 = "
        "data[(__IndexInIndex__T5 & 1'h1) + 1'h0 +: 1]; */\n"
        "/*   wire              __IndexInIndex__T7 = "
        "addr[sel + 4'h4 + 4'h0 +: 1]; */\n"
        "/*   wire              __IndexInIndex__T8 = "
        "addr[5'h0 + 5'h4 + 5'h0 +: 1]; */\n"
        "/*\n"
        "  wire              __IndexInIndex__T9 =\n"
        "    data[(__IndexInIndex__T7 | __IndexInIndex__T8) + 1'h0 +: 1];\n"
        " */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__IndexInIndex__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__IndexInIndex__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c = __IndexInIndex__T6 + b;\n"
        " */\n"
        "    c = data[(addr[N + 4] & 1'h1)] + b;\n"
        '    // @patch-stmt {"id":"__IndexInIndex__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__IndexInIndex__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__IndexInIndex__T9",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d = __IndexInIndex__T9 + c;\n"
        " */\n"
        "    d = data[(addr[sel + 4'h4] | addr[5'h0 + 5'h4])] + c;\n"
        "  end // always_comb\n"
    )

    def test_index_in_index(self):
        self.translate(self.IndexInIndex(), self.SV_index_in_index)

    # Slice in an index expression
    #
    class SliceInIndex(IndexNested):
        @build
        def build_all(s):
            # patch inline outside
            s.a @= s.data[s.addr[:4]]
            # patch spilled inside & inline outside
            s.b @= s.data[s.addr[N : N + 4] + N]

        @comb
        def update(s):
            # patch spilled inside & spilled outside
            s.c /= s.data[s.addr[N : N + 4] + 1] + s.b
            # long line of spill wire
            s.d /= s.data[s.addr[N : N + 4] + s.addr[b5(0) : b5(4)]] + s.c

    SV_slice_in_index = (
        '  // @patch-stmt {"id":"__SliceInIndex__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  assign a = data[addr[3:0] + 4'h0 +: 1];\n"
        " */\n"
        "  assign a = data[addr[3:0]];\n"
        '  // @patch-stmt {"id":"__SliceInIndex__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '  // @patch-stmt {"id":"__SliceInIndex__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire       [3:0]  __SliceInIndex__T2 = "
        "addr[{N, N + 32'h4 - 32'h1} +: 4];\n"
        "  assign b = data[__SliceInIndex__T2 + N[3:0] + 4'h0 +: 1];\n"
        " */\n"
        "  assign b = data[addr[N + 4 - 1 : N] + N[3:0]];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [3:0]  __SliceInIndex__T4 = "
        "addr[{N, N + 32'h4 - 32'h1} +: 4]; */\n"
        "/*   wire              __SliceInIndex__T5 = "
        "data[__SliceInIndex__T4 + 4'h1 + 4'h0 +: 1]; */\n"
        "/*   wire       [3:0]  __SliceInIndex__T6 = "
        "addr[{N, N + 32'h4 - 32'h1} +: 4]; */\n"
        "/*   wire       [3:0]  __SliceInIndex__T7 = "
        "addr[{5'h0, 5'h3} +: 4]; */\n"
        "/*\n"
        "  wire              __SliceInIndex__T8 =\n"
        "    data[__SliceInIndex__T6 + __SliceInIndex__T7 + 4'h0 +: 1];\n"
        " */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__SliceInIndex__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SliceInIndex__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c = __SliceInIndex__T5 + b;\n"
        " */\n"
        "    c = data[addr[N + 4 - 1 : N] + 4'h1] + b;\n"
        '    // @patch-stmt {"id":"__SliceInIndex__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SliceInIndex__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 4\\\\]",'
        '"new":"[\\\\2 : \\\\1]","reason":"RHS slice"}\n'
        '    // @patch-stmt {"id":"__SliceInIndex__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d = __SliceInIndex__T8 + c;\n"
        " */\n"
        "    d = data[addr[N + 4 - 1 : N] + addr[5'h3 : 5'h0]] + c;\n"
        "  end // always_comb\n"
    )

    def test_slice_in_index(self):
        self.translate(self.SliceInIndex(), self.SV_slice_in_index)

    # Part-select in an index expression
    #
    class PartSelInIndex(IndexNested):
        @build
        def build_all(s):
            # patch inline outside
            s.a @= s.data[s.addr[0, 5]]
            # patch spilled inside & inline outside
            s.b @= s.data[s.addr[N + 3, N - 3] + N]

        @comb
        def update(s):
            # patch spilled inside & spilled outside
            s.c /= s.data[s.addr[N, b4(5), DESC] + 1] + s.b
            # long line of spill wire
            s.d /= s.data[s.addr[0, N - 3] + s.addr[8, b32(5)]] + s.c

    SV_part_sel_in_index = (
        '  // @patch-stmt {"id":"__PartSelInIndex__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  assign a = data[addr[32'h0 +: 5] + 5'h0 +: 1];\n"
        " */\n"
        "  assign a = data[addr[0 +: 5]];\n"
        '  // @patch-stmt {"id":"__PartSelInIndex__T2",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '  // @patch-stmt {"id":"__PartSelInIndex__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire       [4:0]  __PartSelInIndex__T2 = "
        "addr[{N + 32'h3, N - 32'h3} +: 5];\n"
        "  assign b = data[__PartSelInIndex__T2 + N[4:0] + 5'h0 +: 1];\n"
        " */\n"
        "  assign b = data[addr[N + 3 +: N - 3] + N[4:0]];\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [4:0]  __PartSelInIndex__T4 = "
        "addr[{N, 4'h5} -: 5]; */\n"
        "/*   wire              __PartSelInIndex__T5 = "
        "data[__PartSelInIndex__T4 + 5'h1 + 5'h0 +: 1]; */\n"
        "/*   wire       [4:0]  __PartSelInIndex__T6 = "
        "addr[{32'h0, N - 32'h3} +: 5]; */\n"
        "/*   wire       [4:0]  __PartSelInIndex__T7 = "
        "addr[{32'h8, 32'h5} +: 5]; */\n"
        "/*\n"
        "  wire              __PartSelInIndex__T8 =\n"
        "    data[__PartSelInIndex__T6 + __PartSelInIndex__T7 + 5'h0 +: 1];\n"
        " */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__PartSelInIndex__T4",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\-: 5\\\\]",'
        '"new":"[\\\\1 -: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInIndex__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    c = __PartSelInIndex__T5 + b;\n"
        " */\n"
        "    c = data[addr[N -: 4'h5] + 5'h1] + b;\n"
        '    // @patch-stmt {"id":"__PartSelInIndex__T6",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInIndex__T7",'
        '"old":"\\\\[\\\\{(.*?), (.*?)\\\\} \\\\+: 5\\\\]",'
        '"new":"[\\\\1 +: \\\\2]","reason":"RHS part-select"}\n'
        '    // @patch-stmt {"id":"__PartSelInIndex__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    d = __PartSelInIndex__T8 + c;\n"
        " */\n"
        "    d = data[addr[0 +: N - 3] + addr[8 +: 5]] + c;\n"
        "  end // always_comb\n"
    )

    def test_part_sel_in_index(self):
        self.translate(self.PartSelInIndex(), self.SV_part_sel_in_index)


# Test patching index expressions in a concatenation.
class TestIndexInConcat(BaseTestCase):
    # In a RHS concatenation
    #
    class InConcatRHS(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(32)
            s.sel = Input(5)
            s.out = Output(4)

            s.a = Logic(4)
            s.b = Logic(4)
            s.out @= s.a | s.b

            s.a @= cat(
                s.in_[s.sel + 4],
                s.in_[s.sel + 3],
                s.in_[s.sel + 2],
                s.in_[s.sel + 1],
            )

        @comb
        def update(s):
            s.b /= cat(
                s.in_[s.sel + 1],
                s.in_[s.sel + 2],
                s.in_[s.sel + 3],
                s.in_[s.sel + 4],
            )

    SV_in_concat_rhs = (
        '  // @patch-stmt {"id":"__InConcatRHS__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__InConcatRHS__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__InConcatRHS__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '  // @patch-stmt {"id":"__InConcatRHS__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "  wire        __InConcatRHS__T1 = in_[sel + 5'h4 + 5'h0 +: 1];\n"
        "  wire        __InConcatRHS__T2 = in_[sel + 5'h3 + 5'h0 +: 1];\n"
        "  wire        __InConcatRHS__T3 = in_[sel + 5'h2 + 5'h0 +: 1];\n"
        "  wire        __InConcatRHS__T4 = in_[sel + 5'h1 + 5'h0 +: 1];\n"
        "  assign a = {__InConcatRHS__T1, __InConcatRHS__T2, "
        "__InConcatRHS__T3, __InConcatRHS__T4};\n"
        " */\n"
        "  assign a = {in_[sel + 5'h4], in_[sel + 5'h3], in_[sel + 5'h2], "
        "in_[sel + 5'h1]};\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire        __InConcatRHS__T5 = "
        "in_[sel + 5'h1 + 5'h0 +: 1]; */\n"
        "/*   wire        __InConcatRHS__T6 = "
        "in_[sel + 5'h2 + 5'h0 +: 1]; */\n"
        "/*   wire        __InConcatRHS__T7 = "
        "in_[sel + 5'h3 + 5'h0 +: 1]; */\n"
        "/*   wire        __InConcatRHS__T8 = "
        "in_[sel + 5'h4 + 5'h0 +: 1]; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__InConcatRHS__T5",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__InConcatRHS__T6",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__InConcatRHS__T7",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__InConcatRHS__T8",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    b = {__InConcatRHS__T5, __InConcatRHS__T6, __InConcatRHS__T7, "
        "__InConcatRHS__T8};\n"
        " */\n"
        "    b = {in_[sel + 5'h1], in_[sel + 5'h2], in_[sel + 5'h3], "
        "in_[sel + 5'h4]};\n"
        "  end // always_comb\n"
    )

    def test_in_concat_rhs(self):
        self.translate(self.InConcatRHS(), self.SV_in_concat_rhs)

    # In a LHS concatenation
    #
    class InConcatLHS(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(4)
            s.sel = Input(5)
            s.out = Output(32)

        @comb
        def update(s):
            s.out /= 0
            cat(
                s.out[s.sel + 1],
                s.out[s.sel + 2],
                s.out[s.sel + 3],
                s.out[s.sel + 4],
            )[:] /= s.in_

    SV_in_concat_lhs = (
        "  // @comb update()\n"
        "/*   wire         __InConcatLHS__T1 = "
        "__out[sel + 5'h1 + 5'h0 +: 1]; */\n"
        "/*   wire         __InConcatLHS__T2 = "
        "__out[sel + 5'h2 + 5'h0 +: 1]; */\n"
        "/*   wire         __InConcatLHS__T3 = "
        "__out[sel + 5'h3 + 5'h0 +: 1]; */\n"
        "/*   wire         __InConcatLHS__T4 = "
        "__out[sel + 5'h4 + 5'h0 +: 1]; */\n"
        "  always_comb begin\n"
        "    __out = 32'h0;\n"
        '    // @patch-stmt {"id":"__InConcatLHS__T1",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__InConcatLHS__T2",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__InConcatLHS__T3",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        '    // @patch-stmt {"id":"__InConcatLHS__T4",'
        '"old":"\\\\[(.*?) \\\\+: 1\\\\]","new":"[\\\\1]",'
        '"reason":"RHS index"}\n'
        "/*\n"
        "    {__InConcatLHS__T1, __InConcatLHS__T2, __InConcatLHS__T3, "
        "__InConcatLHS__T4} = in_;\n"
        " */\n"
        "    {__out[sel + 5'h1], __out[sel + 5'h2], __out[sel + 5'h3], "
        "__out[sel + 5'h4]} = in_;\n"
        "  end // always_comb\n"
    )

    def test_in_concat_lhs(self):
        self.translate(self.InConcatLHS(), self.SV_in_concat_lhs)
