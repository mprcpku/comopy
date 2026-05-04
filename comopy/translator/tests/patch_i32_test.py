# Tests for patching index
#

import pytest

from comopy import *


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(trans_config=TranslatorConfig.debug()):
        yield


GLOBAL_POS = 123
GLOBAL_NEG = -123


# Test patching i32 local parameters and expressions.
class TestLocalParamI32(BaseTestCase):
    class LParamI32(RawModule):
        @build
        def ports(s):
            s.out8 = Output(8)
            s.out32 = Output(32)
            s.out64 = Output(64)

    # Assignments from i32 local parameters
    #
    class ParamAssign(LParamI32):
        @build
        def build_all(s):
            s.var8 = Logic(8)
            s.var32 = Logic(32)
            s.var64 = Logic(64)

            # Truncated
            s.out8 @= GLOBAL_POS
            # Matched
            s.out32 @= GLOBAL_NEG
            # Extended
            s.out64 @= GLOBAL_NEG

        @comb
        def update(s):
            # Truncated
            s.var8 /= GLOBAL_NEG
            # Matched
            s.var32 /= GLOBAL_POS
            # Extended
            s.var64 /= GLOBAL_NEG

    SV_param_assign = (
        "  // Local parameters\n"
        "  localparam [31:0] GLOBAL_POS = 123;\n"
        '  // @patch-stmt {"id":"__ParamAssign__T2",'
        '"old":" GLOBAL_NEG = \\\\d+;","new":" GLOBAL_NEG = -123;",'
        '"reason":"I32 signed"}\n'
        "/*\n"
        "  localparam [31:0] GLOBAL_NEG = 4294967173;\n"
        " */\n"
        "  localparam [31:0] GLOBAL_NEG = -123;\n"
        "\n"
        "  logic      [7:0]  var8;\n"
        "  logic      [31:0] var32;\n"
        "  logic      [63:0] var64;\n"
        "\n"
        "  // @build build_all()\n"
        '  // @patch-stmt {"id":"__ParamAssign__T1",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  assign __out8 = GLOBAL_POS[7:0];\n"
        " */\n"
        "  assign __out8 = GLOBAL_POS;\n"
        "  assign __out32 = GLOBAL_NEG;\n"
        '  // @patch-stmt {"id":"__ParamAssign__T3",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  assign __out64 = {32'h0, GLOBAL_NEG};\n"
        " */\n"
        "  assign __out64 = $signed(GLOBAL_NEG);\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__ParamAssign__T4",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    var8 = GLOBAL_NEG[7:0];\n"
        " */\n"
        "    var8 = GLOBAL_NEG;\n"
        "    var32 = GLOBAL_POS;\n"
        '    // @patch-stmt {"id":"__ParamAssign__T5",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    var64 = {32'h0, GLOBAL_NEG};\n"
        " */\n"
        "    var64 = $signed(GLOBAL_NEG);\n"
        "  end // always_comb\n"
    )

    def test_param_assign(self):
        self.translate(self.ParamAssign(), self.SV_param_assign)

    # Assignments from i32 expressions of local parameters
    #
    class ExprAssign(LParamI32):
        @build
        def build_all(s):
            s.a = Logic(8)
            s.b = Logic(8)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(64)

            # Truncated
            s.out8 @= GLOBAL_POS & 0xFF
            # Matched
            s.out32 @= GLOBAL_NEG + 1
            # Extended
            s.out64 @= GLOBAL_NEG + (GLOBAL_POS << 1)

        @comb
        def update(s):
            # Unary
            s.a /= ~GLOBAL_NEG
            # Binary
            s.b /= GLOBAL_POS + 1
            # Shift
            s.c /= GLOBAL_NEG >> 1
            # Conditional
            s.d /= GLOBAL_POS if -GLOBAL_NEG > GLOBAL_POS else GLOBAL_NEG
            # Extended
            s.e /= GLOBAL_NEG + (GLOBAL_POS << 1)

    SV_expr_assign = (
        "  // Local parameters\n"
        "  localparam [31:0] GLOBAL_POS = 123;\n"
        '  // @patch-stmt {"id":"__ExprAssign__T3",'
        '"old":" GLOBAL_NEG = \\\\d+;","new":" GLOBAL_NEG = -123;",'
        '"reason":"I32 signed"}\n'
        "/*\n"
        "  localparam [31:0] GLOBAL_NEG = 4294967173;\n"
        " */\n"
        "  localparam [31:0] GLOBAL_NEG = -123;\n"
        "\n"
        "  logic      [7:0]  a;\n"
        "  logic      [7:0]  b;\n"
        "  logic      [15:0] c;\n"
        "  logic      [15:0] d;\n"
        "  logic      [63:0] e;\n"
        "\n"
        "  // @build build_all()\n"
        '  // @patch-stmt {"id":"__ExprAssign__T1",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ExprAssign__T2",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  wire       [31:0] __ExprAssign__T1 = GLOBAL_POS & 32'hFF;\n"
        "  assign __out8 = __ExprAssign__T1[7:0];\n"
        " */\n"
        "  assign __out8 = GLOBAL_POS & 32'hFF;\n"
        "  assign __out32 = GLOBAL_NEG + 32'h1;\n"
        '  // @patch-stmt {"id":"__ExprAssign__T4",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ExprAssign__T5",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  wire       [31:0] __ExprAssign__T4 = GLOBAL_NEG "
        "+ (GLOBAL_POS << {32'h1});\n"
        "  assign __out64 = {32'h0, __ExprAssign__T4};\n"
        " */\n"
        "  assign __out64 = $signed(GLOBAL_NEG + (GLOBAL_POS << 1));\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire       [31:0] __ExprAssign__T6 = ~GLOBAL_NEG; */\n"
        "/*   wire       [31:0] __ExprAssign__T8 = GLOBAL_POS + 32'h1; */\n"
        "/*\n"
        "  wire       [31:0] __ExprAssign__T10 =\n"
        "    $unsigned($signed($signed(GLOBAL_NEG) >>> {32'h1}));\n"
        " */\n"
        "/*\n"
        "  wire       [31:0] __ExprAssign__T12 =\n"
        "    32'h0 - GLOBAL_NEG > GLOBAL_POS ? GLOBAL_POS : GLOBAL_NEG;\n"
        " */\n"
        "/*   wire       [31:0] __ExprAssign__T14 = GLOBAL_NEG "
        "+ (GLOBAL_POS << {32'h1}); */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__ExprAssign__T6",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T7",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    a = __ExprAssign__T6[7:0];\n"
        " */\n"
        "    a = ~GLOBAL_NEG;\n"
        '    // @patch-stmt {"id":"__ExprAssign__T8",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T9",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    b = __ExprAssign__T8[7:0];\n"
        " */\n"
        "    b = GLOBAL_POS + 32'h1;\n"
        '    // @patch-stmt {"id":"__ExprAssign__T10",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T11",'
        '"old":"= (.*?)\\\\[15:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    c = __ExprAssign__T10[15:0];\n"
        " */\n"
        "    c = $unsigned($signed($signed(GLOBAL_NEG) >>> 1));\n"
        '    // @patch-stmt {"id":"__ExprAssign__T12",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T13",'
        '"old":"= (.*?)\\\\[15:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    d = __ExprAssign__T12[15:0];\n"
        " */\n"
        "    d = 32'h0 - GLOBAL_NEG > GLOBAL_POS ? GLOBAL_POS : GLOBAL_NEG;\n"
        '    // @patch-stmt {"id":"__ExprAssign__T14",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T15",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    e = {32'h0, __ExprAssign__T14};\n"
        " */\n"
        "    e = $signed(GLOBAL_NEG + (GLOBAL_POS << 1));\n"
        "  end // always_comb\n"
    )

    def test_expr_assign(self):
        self.translate(self.ExprAssign(), self.SV_expr_assign)


# Test patching i32 module parameters and expressions.
class TestModuleParamI32(BaseTestCase):
    class MParamI32(RawModule):
        @build
        def ports(s):
            s.out8 = Output(8)
            s.out32 = Output(32)
            s.out64 = Output(64)

    # Assignments from i32 module parameters
    #
    class ParamAssign(MParamI32):
        POS = ModuleParam(123)
        NEG = ModuleParam(-123)

        @build
        def build_all(s):
            s.var8 = Logic(8)
            s.var32 = Logic(32)
            s.var64 = Logic(64)

            # Truncated
            s.out8 @= s.POS
            # Matched
            s.out32 @= s.NEG
            # Extended
            s.out64 @= s.NEG

        @comb
        def update(s):
            # Truncated
            s.var8 /= s.NEG
            # Matched
            s.var32 /= s.POS
            # Extended
            s.var64 /= s.NEG

    SV_param_assign = (
        "  logic [7:0]  var8;\n"
        "  logic [31:0] var32;\n"
        "  logic [63:0] var64;\n"
        "\n"
        "  // @build build_all()\n"
        '  // @patch-stmt {"id":"__ParamAssign__T1",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ParamAssign__T2",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  wire  [31:0] __ParamAssign__T1 = POS;\n"
        "  assign __out8 = __ParamAssign__T1[7:0];\n"
        " */\n"
        "  assign __out8 = POS;\n"
        "  assign __out32 = NEG;\n"
        '  // @patch-stmt {"id":"__ParamAssign__T3",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ParamAssign__T4",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  assign __out64 = {32'h0, NEG};\n"
        " */\n"
        "  assign __out64 = $signed(NEG);\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire  [31:0] __ParamAssign__T5 = NEG; */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__ParamAssign__T5",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ParamAssign__T6",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    var8 = __ParamAssign__T5[7:0];\n"
        " */\n"
        "    var8 = NEG;\n"
        "    var32 = POS;\n"
        '    // @patch-stmt {"id":"__ParamAssign__T7",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ParamAssign__T8",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    var64 = {32'h0, NEG};\n"
        " */\n"
        "    var64 = $signed(NEG);\n"
        "  end // always_comb\n"
    )

    def test_param_assign(self):
        self.translate(self.ParamAssign(), self.SV_param_assign)

    # Assignments from i32 expressions of module parameters
    #
    class ExprAssign(MParamI32):
        POS = ModuleParam(123)
        NEG = ModuleParam(-123)

        @build
        def build_all(s):
            s.a = Logic(8)
            s.b = Logic(8)
            s.c = Logic(16)
            s.d = Logic(16)
            s.e = Logic(64)

            # Truncated
            s.out8 @= s.POS & 0xFF
            # Matched
            s.out32 @= s.NEG + 1
            # Extended
            s.out64 @= s.NEG + (s.POS << 1)

        @comb
        def update(s):
            # Unary
            s.a /= ~s.NEG
            # Binary
            s.b /= s.POS + 1
            # Shift
            s.c /= s.NEG >> 1
            # Conditional
            s.d /= s.POS if -s.NEG > s.POS else s.NEG
            # Extended
            s.e /= s.NEG + (s.POS << 1)

    SV_expr_assign = (
        "  logic [7:0]  a;\n"
        "  logic [7:0]  b;\n"
        "  logic [15:0] c;\n"
        "  logic [15:0] d;\n"
        "  logic [63:0] e;\n"
        "\n"
        "  // @build build_all()\n"
        '  // @patch-stmt {"id":"__ExprAssign__T1",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ExprAssign__T2",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  wire  [31:0] __ExprAssign__T1 = POS & 32'hFF;\n"
        "  assign __out8 = __ExprAssign__T1[7:0];\n"
        " */\n"
        "  assign __out8 = POS & 32'hFF;\n"
        "  assign __out32 = NEG + 32'h1;\n"
        '  // @patch-stmt {"id":"__ExprAssign__T3",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ExprAssign__T4",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  wire  [31:0] __ExprAssign__T3 = NEG + (POS << {32'h1});\n"
        "  assign __out64 = {32'h0, __ExprAssign__T3};\n"
        " */\n"
        "  assign __out64 = $signed(NEG + (POS << 1));\n"
        "\n"
        "  // @comb update()\n"
        "/*   wire  [31:0] __ExprAssign__T5 = ~(NEG); */\n"
        "/*   wire  [31:0] __ExprAssign__T7 = POS + 32'h1; */\n"
        "/*   wire  [31:0] __ExprAssign__T9 "
        "= $unsigned($signed($signed(NEG) >>> {32'h1})); */\n"
        "/*   wire  [31:0] __ExprAssign__T11 "
        "= 32'h0 - NEG > POS ? POS : NEG; */\n"
        "/*   wire  [31:0] __ExprAssign__T13 = NEG + (POS << {32'h1}); */\n"
        "  always_comb begin\n"
        '    // @patch-stmt {"id":"__ExprAssign__T5",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T6",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    a = __ExprAssign__T5[7:0];\n"
        " */\n"
        "    a = ~(NEG);\n"
        '    // @patch-stmt {"id":"__ExprAssign__T7",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T8",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    b = __ExprAssign__T7[7:0];\n"
        " */\n"
        "    b = POS + 32'h1;\n"
        '    // @patch-stmt {"id":"__ExprAssign__T9",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T10",'
        '"old":"= (.*?)\\\\[15:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    c = __ExprAssign__T9[15:0];\n"
        " */\n"
        "    c = $unsigned($signed($signed(NEG) >>> 1));\n"
        '    // @patch-stmt {"id":"__ExprAssign__T11",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T12",'
        '"old":"= (.*?)\\\\[15:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    d = __ExprAssign__T11[15:0];\n"
        " */\n"
        "    d = 32'h0 - NEG > POS ? POS : NEG;\n"
        '    // @patch-stmt {"id":"__ExprAssign__T13",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '    // @patch-stmt {"id":"__ExprAssign__T14",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "    e = {32'h0, __ExprAssign__T13};\n"
        " */\n"
        "    e = $signed(NEG + (POS << 1));\n"
        "  end // always_comb\n"
    )

    def test_expr_assign(self):
        self.translate(self.ExprAssign(), self.SV_expr_assign)


# Testing patch i32 function return values and expressions.
class TestFuncReturnI32(BaseTestCase):
    class FuncReturnI32(RawModule):
        @build
        def ports(s):
            s.out8 = Output(8)
            s.out32 = Output(32)
            s.out64 = Output(64)

    # Assignments from i32 function return values
    #
    class ReturnAssign(FuncReturnI32):
        @build
        def build_all(s):
            s.var8 = Logic(8)
            s.var32 = Logic(32)
            s.var64 = Logic(64)

            # Truncated
            s.out8 @= s.out8.W
            # Matched
            s.out32 @= s.out32.W
            # Extended
            s.out64 @= s.out64.W

        # Can't patch $bits() in always blocks.
        # reg  GEN;
        # always_comb begin
        #   GEN = $bits(out8);
        #   ...
        # end

    SV_return_assign = (
        '  // @patch-stmt {"id":"__ReturnAssign__T1",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ReturnAssign__T2",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  wire  [31:0] __ReturnAssign__T1 = $bits(__out8);\n"
        "  assign __out8 = __ReturnAssign__T1[7:0];\n"
        " */\n"
        "  assign __out8 = $bits(__out8);\n"
        "  assign __out32 = $bits(__out32);\n"
        '  // @patch-stmt {"id":"__ReturnAssign__T3",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ReturnAssign__T4",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  assign __out64 = {32'h0, $bits(__out64)};\n"
        " */\n"
        "  assign __out64 = $signed($bits(__out64));\n"
    )

    def test_return_assign(self):
        self.translate(self.ReturnAssign(), self.SV_return_assign)

    # Assignments from i32 expressions of function return values
    #
    class ExprAssign(FuncReturnI32):
        @build
        def build_all(s):
            # Truncated
            s.out8 @= s.out8.W & 0xFF
            # Matched
            s.out32 @= s.out32.W + 1
            # Extended
            s.out64 @= s.out64.W + (s.out8.W << 1)

    SV_expr_assign = (
        '  // @patch-stmt {"id":"__ExprAssign__T1",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ExprAssign__T2",'
        '"old":"= (.*?)\\\\[7:0\\\\];","new":"= \\\\1;",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  wire  [31:0] __ExprAssign__T1 = $bits(__out8) & 32'hFF;\n"
        "  assign __out8 = __ExprAssign__T1[7:0];\n"
        " */\n"
        "  assign __out8 = $bits(__out8) & 32'hFF;\n"
        "  assign __out32 = $bits(__out32) + 32'h1;\n"
        '  // @patch-stmt {"id":"__ExprAssign__T3",'
        '"old":"","new":"","reason":"I32 expr"}\n'
        '  // @patch-stmt {"id":"__ExprAssign__T4",'
        '"old":"= \\\\{32\'h0, (.*?)\\\\};","new":"= $signed(\\\\1);",'
        '"reason":"I32 assign"}\n'
        "/*\n"
        "  wire  [31:0] __ExprAssign__T3 = $bits(__out64) "
        "+ ($bits(__out8) << {32'h1});\n"
        "  assign __out64 = {32'h0, __ExprAssign__T3};\n"
        " */\n"
        "  assign __out64 = $signed($bits(__out64) "
        "+ ($bits(__out8) << 1));\n"
    )

    def test_expr_assign(self):
        self.translate(self.ExprAssign(), self.SV_expr_assign)
