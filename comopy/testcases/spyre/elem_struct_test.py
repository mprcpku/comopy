# Tests for SPYRE structural element: packed struct
#

import pytest

from comopy import *
from comopy.bits import b1, b8, b16

# Test with different simulator types.
sim_types = [
    SimulatorConfig.scheduled(),
    SimulatorConfig.event(),
    SimulatorConfig.auto(),
]


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True, params=sim_types)
def with_comopy_context(request):
    with comopy_context(ir_config=IRConfig.debug(), sim_config=request.param):
        yield


# Test packed struct variables.
class TestStruct(BaseTestCase):
    class StructTop(RawModule):
        @build
        def ports(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.out = Output(8)

    class IO(IOStruct):
        in1 = Input(8)
        in2 = Input(8)
        out = Output(8)

    # Access struct fields in assignment statements.
    #
    class AssignField(StructTop):
        class Struct(PackedStruct):
            a = Logic(4)
            b = Logic(4)
            c = Logic(8)

        @build
        def declare(s):
            s.s1 = s.Struct()
            s.s2 = s.Struct()

        @comb
        def update(s):
            cat(s.s1.a, s.s1.b)[:] /= s.in1
            s.s1.c /= s.in2
            s.s2.a /= s.s1.a
            s.s2.b /= s.s1.b
            s.s2.c /= s.s1.c
            s.out /= cat(s.s2.c[:4], s.s2.b[:2], s.s2.a[:2])

    TV_struct_field = [IO(), (0b1010_1100, 0b0101_0011, 0b0011_0010)]
    SV_assign_field = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed "
        "{logic [3:0] a; logic [3:0] b; logic [7:0] c; } Struct;\n"
        "`endif // _TYPESCOPE_global\n"
        "module AssignField(\n"
        "  input  [7:0] in1,\n"
        "               in2,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]  __out;\n"
        "\n"
        "  Struct       s1;\n"
        "  Struct       s2;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    {s1.a, s1.b} = in1;\n"
        "    s1.c = in2;\n"
        "    s2.a = s1.a;\n"
        "    s2.b = s1.b;\n"
        "    s2.c = s1.c;\n"
        "    __out = {s2.c[3:0], s2.b[1:0], s2.a[1:0]};\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_assign_field(self):
        self.simulate(self.AssignField(), self.TV_struct_field)
        self.translate(self.AssignField(), self.SV_assign_field)

    # Access struct fields in connections.
    #
    class ConnectField(StructTop):
        class Struct(PackedStruct):
            a = Logic(4)
            b = Logic(4)
            c = Logic(8)

        @build
        def connect(s):
            s.s1 = s.Struct()
            s.s2 = s.Struct()

            cat(s.s1.a, s.s1.b)[:] @= s.in1
            s.s1.c @= s.in2
            s.s2.a @= s.s1.a
            s.s2.b @= s.s1.b
            s.s2.c @= s.s1.c
            s.out @= cat(s.s2.c[:4], s.s2.b[:2], s.s2.a[:2])

    SV_connect_field = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed "
        "{logic [3:0] a; logic [3:0] b; logic [7:0] c; } Struct;\n"
        "`endif // _TYPESCOPE_global\n"
        "module ConnectField(\n"
        "  input  [7:0] in1,\n"
        "               in2,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]  __out;\n"
        "\n"
        "  Struct       s1;\n"
        "  Struct       s2;\n"
        "\n"
        "  // @build connect()\n"
        "  assign {s1.a, s1.b} = in1;\n"
        "  assign s1.c = in2;\n"
        "  assign s2.a = s1.a;\n"
        "  assign s2.b = s1.b;\n"
        "  assign s2.c = s1.c;\n"
        "  assign __out = {s2.c[3:0], s2.b[1:0], s2.a[1:0]};\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_connect_field(self):
        self.simulate(self.ConnectField(), self.TV_struct_field)
        self.translate(self.ConnectField(), self.SV_connect_field)

    # Access struct fields in port connections.
    #
    class ConnPortField(StructTop):
        class Struct(PackedStruct):
            a = Logic(4)
            b = Logic(4)
            c = Logic(8)

        class Buffer8(RawModule):
            @build
            def build_all(s):
                s.in_ = Input(8)
                s.out = Output(8)
                s.out @= s.in_

        @build
        def connect(s):
            s.s1 = s.Struct()
            s.s2 = s.Struct()
            s.tmp = Logic(8)
            s.buf1 = s.Buffer8(in_=s.in2, out=s.s1.c)
            s.buf2 = s.Buffer8(in_=s.s2.c, out=s.tmp)

            cat(s.s1.a, s.s1.b)[:] @= s.in1
            s.s2.a @= s.s1.a
            s.s2.b @= s.s1.b
            s.s2.c @= s.s1.c
            s.out @= cat(s.tmp[:4], s.s2.b[:2], s.s2.a[:2])

    SV_bind_field = (
        "module ConnPortField(\n"
        "  input  [7:0] in1,\n"
        "               in2,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]  __out;\n"
        "\n"
        "  Struct       s1;\n"
        "  Struct       s2;\n"
        "  logic [7:0]  tmp;\n"
        "\n"
        "  // Buffer8 buf1\n"
        "  // s.buf1 = s.Buffer8(in_=s.in2, out=s.s1.c)\n"
        "  Buffer8 buf1 (\n"
        "    .in_ (in2),\n"
        "    .out (s1.c)\n"
        "  );\n"
        "\n"
        "  // Buffer8 buf2\n"
        "  // s.buf2 = s.Buffer8(in_=s.s2.c, out=s.tmp)\n"
        "  Buffer8 buf2 (\n"
        "    .in_ (s2.c),\n"
        "    .out (tmp)\n"
        "  );\n"
        "\n"
        "\n"
        "  // @build connect()\n"
        "  assign {s1.a, s1.b} = in1;\n"
        "  assign s2.a = s1.a;\n"
        "  assign s2.b = s1.b;\n"
        "  assign s2.c = s1.c;\n"
        "  assign __out = {tmp[3:0], s2.b[1:0], s2.a[1:0]};\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_bind_field(self):
        self.simulate(self.ConnPortField(), self.TV_struct_field)
        self.translate(self.ConnPortField(), self.SV_bind_field)

    # Packed assignments
    #
    class AssignPacked(StructTop):
        class StructA(PackedStruct):
            a = Logic(4)
            b = Logic(4)
            c = Logic(8)

        class StructB(PackedStruct):
            x = Logic(8)
            y = Logic(8)

        @build
        def declare(s):
            s.s1 = s.StructA()
            s.s2 = s.StructA()
            s.s3 = s.StructB()
            s.vec = Logic(16)

        @comb
        def update(s):
            # struct <- vec
            s.s1 /= cat(s.in1, s.in2)
            # struct <- struct
            s.s2 /= s.s1
            # struct <- struct (different type)
            s.s3 /= s.s2
            # vec <- struct
            s.vec /= s.s3
            s.out /= s.vec[4, 8]

    TV_struct_packed = [IO(), (0b1010_1100, 0b0101_0011, 0b1100_0101)]
    SV_assign_packed = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed {logic [3:0] a; logic [3:0] b; "
        "logic [7:0] c; } StructA;\n"
        "  typedef struct packed {logic [7:0] x; logic [7:0] y; } StructB;\n"
        "`endif // _TYPESCOPE_global\n"
        "module AssignPacked(\n"
        "  input  [7:0] in1,\n"
        "               in2,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]   __out;\n"
        "\n"
        "  StructA       s1;\n"
        "  StructA       s2;\n"
        "  StructB       s3;\n"
        "  logic [15:0]  vec;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    s1 = /*cast(bit)*/{in1, in2};\n"
        "    s2 = s1;\n"
        "    s3 = s2;\n"
        "    vec = /*cast(bit[15:0])*/s3;\n"
        "    __out = vec[4 +: 8];\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_assign_packed(self):
        self.simulate(self.AssignPacked(), self.TV_struct_packed)
        self.translate(self.AssignPacked(), self.SV_assign_packed)

    # Packed connections
    #
    class ConnectPacked(StructTop):
        class StructA(PackedStruct):
            a = Logic(4)
            b = Logic(4)
            c = Logic(8)

        class StructB(PackedStruct):
            x = Logic(8)
            y = Logic(8)

        @build
        def connect(s):
            s.s1 = s.StructA()
            s.s2 = s.StructA()
            s.s3 = s.StructB()
            s.vec = Logic(16)
            s.out @= s.vec[4, 8]

            # struct <- vec
            s.s1 @= cat(s.in1, s.in2)
            # struct <- struct
            s.s2 @= s.s1
            # struct <- struct (different type)
            s.s3 @= s.s2
            # vec <- struct
            s.vec @= s.s3

    SV_connect_packed = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed {logic [3:0] a; logic [3:0] b; "
        "logic [7:0] c; } StructA;\n"
        "  typedef struct packed {logic [7:0] x; logic [7:0] y; } StructB;\n"
        "`endif // _TYPESCOPE_global\n"
        "module ConnectPacked(\n"
        "  input  [7:0] in1,\n"
        "               in2,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]   __out;\n"
        "\n"
        "  StructA       s1;\n"
        "  StructA       s2;\n"
        "  StructB       s3;\n"
        "  logic [15:0]  vec;\n"
        "\n"
        "  // @build connect()\n"
        "  assign __out = vec[4 +: 8];\n"
        "  assign s1 = /*cast(bit)*/{in1, in2};\n"
        "  assign s2 = s1;\n"
        "  assign s3 = s2;\n"
        "  assign vec = /*cast(bit[15:0])*/s3;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_connect_packed(self):
        self.simulate(self.ConnectPacked(), self.TV_struct_packed)
        self.translate(self.ConnectPacked(), self.SV_connect_packed)

    # Packed accesses in expressions
    #
    class StructExpr(StructTop):
        class Struct(PackedStruct):
            a = Logic(4)
            b = Logic(4)
            c = Logic(8)

        @build
        def declare(s):
            s.x = Logic(8)
            s.y = Logic(16)
            s.z = Logic(8)
            s.s1 = s.Struct()
            s.s2 = s.Struct()
            # LHS packed
            s.s1 @= cat(s.in1, s.in2)
            # LHS field
            s.s2.a @= s.in1[4:]
            # LHS field part-select
            s.s2.b[:] @= s.in1[:4]
            s.s2.c[0, 8] @= s.in2

        @comb
        def update(s):
            # RHS packed part-select
            s.x /= s.s1[:8] & s.s2[:8]
            # RHS packed
            s.y /= s.s1 | s.s2
            # RHS field and field part-select
            s.z /= s.s1.c | s.s2.c[:] | s.y[8:]
            s.out /= s.x ^ s.z

    TV_struct_expr = [IO(), (0b1010_1100, 0b0101_0011, 0b1010_1100)]
    SV_struct_expr = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed {logic [3:0] a; logic [3:0] b; "
        "logic [7:0] c; } Struct;\n"
        "`endif // _TYPESCOPE_global\n"
        "module StructExpr(\n"
        "  input  [7:0] in1,\n"
        "               in2,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]  __out;\n"
        "\n"
        "  logic [7:0]  x;\n"
        "  logic [15:0] y;\n"
        "  logic [7:0]  z;\n"
        "  Struct       s1;\n"
        "  Struct       s2;\n"
        "\n"
        "  // @build declare()\n"
        "  assign s1 = /*cast(bit)*/{in1, in2};\n"
        "  assign s2.a = in1[7:4];\n"
        "  assign s2.b[3:0] = in1[3:0];\n"
        "  assign s2.c[0 +: 8] = in2;\n"
        "\n"
        "  // @comb update()\n"
        "  wire  [15:0] _GEN = /*cast(bit[15:0])*/s1;\n"
        "  wire  [15:0] _GEN_0 = /*cast(bit[15:0])*/s2;\n"
        "  wire  [15:0] _GEN_1 = /*cast(bit[15:0])*/s1;\n"
        "  wire  [15:0] _GEN_2 = /*cast(bit[15:0])*/s2;\n"
        "  always_comb begin\n"
        "    x = _GEN[7:0] & _GEN_0[7:0];\n"
        "    y = _GEN_1 | _GEN_2;\n"
        "    z = s1.c | s2.c | y[15:8];\n"
        "    __out = x ^ z;\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_struct_expr(self):
        self.simulate(self.StructExpr(), self.TV_struct_expr)
        self.translate(self.StructExpr(), self.SV_struct_expr)

    # Packed accesses in concatenation
    #
    class ConcatPacked(StructTop):
        class Struct(PackedStruct):
            a = Logic(4)
            b = Logic(4)
            c = Logic(8)

        @build
        def declare(s):
            s.s1 = s.Struct()
            s.s2 = s.Struct()
            s.x = Logic(8)
            s.y = Logic(8)
            s.temp = Logic(24)
            cat(s.s1, s.x)[:] @= cat(s.in1, s.in2, s.in1)

        @comb
        def update(s):
            cat(s.s2, s.y)[:] /= cat(s.in1, s.in2, s.in2)
            s.temp /= cat(s.s1, s.s2[8:])
            s.out /= s.temp[4, 8]

    TV_concat_packed = [IO(), (0b1010_1100, 0b0101_0011, 0b0011_1010)]
    SV_concat_packed = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed {logic [3:0] a; logic [3:0] b; "
        "logic [7:0] c; } Struct;\n"
        "`endif // _TYPESCOPE_global\n"
        "module ConcatPacked(\n"
        "  input  [7:0] in1,\n"
        "               in2,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]  __out;\n"
        "\n"
        "  Struct       s1;\n"
        "  Struct       s2;\n"
        "  logic [7:0]  x;\n"
        "  logic [7:0]  y;\n"
        "  logic [23:0] temp;\n"
        "\n"
        "  // @build declare()\n"
        "  assign {/*cast(bit[15:0])*/s1, x} = {in1, in2, in1};\n"
        "\n"
        "  // @comb update()\n"
        "  wire  [15:0] _GEN = /*cast(bit[15:0])*/s2;\n"
        "  always_comb begin\n"
        "    {/*cast(bit[15:0])*/s2, y} = {in1, in2, in2};\n"
        "    temp = {/*cast(bit[15:0])*/s1, _GEN[15:8]};\n"
        "    __out = temp[4 +: 8];\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_concat_packed(self):
        self.simulate(self.ConcatPacked(), self.TV_concat_packed)
        self.translate(self.ConcatPacked(), self.SV_concat_packed)


# Test packed struct variables in sequential logic.
class TestStructReg(BaseTestCase):
    class StructTop(Module):
        @build
        def ports(s):
            s.reset = Input()
            s.in_ = Input(8)
            s.out = Output(8)

    class IO(IOStruct):
        reset = Input()
        in_ = Input(8)
        out = Output(8)

    # Packed struct variable used in sequential logic
    #
    class StructReg(StructTop):
        class ShiftRegs(PackedStruct):
            a = Logic(8)
            b = Logic(8)
            c = Logic(8)

        @build
        def build_all(s):
            s.regs = s.ShiftRegs()
            s.out @= s.regs.c

        @seq
        def shift(s):
            if s.reset:
                s.regs <<= 0
            else:
                s.regs.a <<= s.in_
                s.regs.b <<= s.regs.a
                s.regs.c <<= s.regs.b

    TV_struct_reg = [
        IO(),
        (1, 0xAB, 0),
        (0, 0x11, 0),
        (0, 0x22, 0),
        (0, 0x33, 0x11),
        (0, 0x44, 0x22),
        (0, 0x55, 0x33),
        (1, 0x66, 0),
    ]
    SV_struct_reg = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed {logic [7:0] a; logic [7:0] b; "
        "logic [7:0] c; } ShiftRegs;\n"
        "`endif // _TYPESCOPE_global\n"
        "module StructReg(\n"
        "  input        clk,\n"
        "               reset,\n"
        "  input  [7:0] in_,\n"
        "  output [7:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]     __out;\n"
        "\n"
        "  ShiftRegs       regs;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = regs.c;\n"
        "\n"
        "  // @seq shift()\n"
        "  always @(posedge clk) begin\n"
        "    if (reset)\n"
        "      regs <= /*cast(bit)*/24'h0;\n"
        "    else begin\n"
        "      regs.a <= in_;\n"
        "      regs.b <= regs.a;\n"
        "      regs.c <= regs.b;\n"
        "    end\n"
        "  end // always @(posedge)\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_struct_reg(self):
        self.simulate(self.StructReg(), self.TV_struct_reg)
        self.translate(self.StructReg(), self.SV_struct_reg)


class AddIn(PackedStruct):
    a = Logic(8)
    b = Logic(8)
    cin = Logic()


class Sum(PackedStruct):
    cout = Logic()
    sum = Logic(8)


class Adder(RawModule):
    @build
    def build_all(s):
        s.in_ = AddIn().input()
        s.out = Sum().output()
        s.out @= s.in_.a.S.ext(9) + s.in_.b.S.ext(9) + s.in_.cin.ext(9)


class Buffer8(RawModule):
    @build
    def build_all(s):
        s.in_ = Input(8)
        s.out = Output(8)
        s.out @= s.in_


class BufferAddIn(RawModule):
    @build
    def build_all(s):
        s.in_ = AddIn().input()
        s.out = AddIn().output()
        s.out @= s.in_


class BufferSum(RawModule):
    @build
    def build_all(s):
        s.in_ = Sum().input()
        s.out = Sum().output()
        s.out @= s.in_


# Test packed struct ports.
class TestStructPort(BaseTestCase):
    class StructTop(RawModule):
        @build
        def ports(s):
            s.in1 = Input(16)
            s.in2 = Input(16)
            s.sum = Output(16)
            s.cout = Output()

    class IO(IOStruct):
        in1 = Input(16)
        in2 = Input(16)
        sum = Output(16)
        cout = Output()

    # Connect packed struct ports by order.
    #
    class StructPortByOrder(StructTop):
        @build
        def build_all(s):
            s.lo_in = AddIn()
            s.lo_out = Sum()
            s.lo_in @= cat(s.in1[:8], s.in2[:8], b1(0))
            s.lo_adder = Adder(s.lo_in, s.lo_out)

            s.hi_in = AddIn()
            s.hi_out = Sum()
            s.hi_in @= cat(s.in1[8:], s.in2[8:], s.lo_out.cout)
            s.hi_adder = Adder(s.hi_in, s.hi_out)
            s.sum @= cat(s.hi_out.sum, s.lo_out.sum)
            s.cout @= s.hi_out.cout

    TV = [
        IO(),
        (0x0, 0x0, 0x0, 0),
        (0x0, 0x1111, 0x1111, 0),
        (0x5555, 0x6666, 0xBBBB, 0),
        (0x0080, 0x0080, 0x0100, 0),
        (0x8000, 0x8000, 0x0000, 1),
        (0xFFFF, 0xFFFF, 0xFFFE, 1),
        (-1, -1, b16(-2), 1),
    ]
    SV_port_by_order = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed {logic [7:0] a; logic [7:0] b; "
        "logic cin; } AddIn;\n"
        "  typedef struct packed {logic cout; logic [7:0] sum; } Sum;\n"
        "`endif // _TYPESCOPE_global\n"
        "module Adder(\n"
        "  input  AddIn in_,\n"
        "  output Sum   out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  Sum __out;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out =\n"
        "    /*cast(bit)*/{{1{in_.a[7]}}, in_.a} + {{1{in_.b[7]}}, in_.b} "
        "+ {8'h0, in_.cin};\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
        "\n"
        "module StructPortByOrder(\n"
        "  input  [15:0] in1,\n"
        "                in2,\n"
        "  output [15:0] sum,\n"
        "  output        cout\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __sum;\n"
        "  logic        __cout;\n"
        "\n"
        "  AddIn        lo_in;\n"
        "  Sum          lo_out;\n"
        "\n"
        "  // Adder lo_adder\n"
        "  // s.lo_adder = Adder(s.lo_in, s.lo_out)\n"
        "  Adder lo_adder (\n"
        "    .in_ (lo_in),\n"
        "    .out (lo_out)\n"
        "  );\n"
        "\n"
        "  AddIn        hi_in;\n"
        "  Sum          hi_out;\n"
        "\n"
        "  // Adder hi_adder\n"
        "  // s.hi_adder = Adder(s.hi_in, s.hi_out)\n"
        "  Adder hi_adder (\n"
        "    .in_ (hi_in),\n"
        "    .out (hi_out)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign lo_in = /*cast(bit)*/{in1[7:0], in2[7:0], 1'h0};\n"
        "  assign hi_in = /*cast(bit)*/{in1[15:8], in2[15:8], lo_out.cout};\n"
        "  assign __sum = {hi_out.sum, lo_out.sum};\n"
        "  assign __cout = hi_out.cout;\n"
        "\n"
        "\n"
        "  assign sum = __sum;\n"
        "  assign cout = __cout;\n"
        "endmodule\n"
    )

    def test_struct_port_by_order(self):
        self.simulate(self.StructPortByOrder(), self.TV)
        self.translate(self.StructPortByOrder(), self.SV_port_by_order)

    # Connect packed struct ports by name.
    #
    class StructPortByName(StructTop):
        @build
        def build_all(s):
            s.lo_in = AddIn()
            s.lo_out = Sum()
            s.lo_in.a @= s.in1[:8]
            s.lo_in.b @= s.in2[:8]
            s.lo_in.cin @= 0
            s.lo_adder = Adder(out=s.lo_out, in_=s.lo_in)

            s.hi_in = AddIn()
            s.hi_out = Sum()
            s.hi_in.a @= s.in1[8:]
            s.hi_in.b @= s.in2[8:]
            s.hi_in.cin @= s.lo_out.cout
            s.hi_adder = Adder(in_=s.hi_in, out=s.hi_out)
            s.sum @= cat(s.hi_out.sum, s.lo_out.sum)
            s.cout @= s.hi_out.cout

    SV_port_by_name = (
        "module StructPortByName(\n"
        "  input  [15:0] in1,\n"
        "                in2,\n"
        "  output [15:0] sum,\n"
        "  output        cout\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __sum;\n"
        "  logic        __cout;\n"
        "\n"
        "  AddIn        lo_in;\n"
        "  Sum          lo_out;\n"
        "\n"
        "  // Adder lo_adder\n"
        "  // s.lo_adder = Adder(out=s.lo_out, in_=s.lo_in)\n"
        "  Adder lo_adder (\n"
        "    .in_ (lo_in),\n"
        "    .out (lo_out)\n"
        "  );\n"
        "\n"
        "  AddIn        hi_in;\n"
        "  Sum          hi_out;\n"
        "\n"
        "  // Adder hi_adder\n"
        "  // s.hi_adder = Adder(in_=s.hi_in, out=s.hi_out)\n"
        "  Adder hi_adder (\n"
        "    .in_ (hi_in),\n"
        "    .out (hi_out)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign lo_in.a = in1[7:0];\n"
        "  assign lo_in.b = in2[7:0];\n"
        "  assign lo_in.cin = 1'h0;\n"
        "  assign hi_in.a = in1[15:8];\n"
        "  assign hi_in.b = in2[15:8];\n"
        "  assign hi_in.cin = lo_out.cout;\n"
        "  assign __sum = {hi_out.sum, lo_out.sum};\n"
        "  assign __cout = hi_out.cout;\n"
        "\n"
        "\n"
        "  assign sum = __sum;\n"
        "  assign cout = __cout;\n"
        "endmodule\n"
    )

    def test_struct_port_by_name(self):
        self.simulate(self.StructPortByName(), self.TV)
        self.translate(self.StructPortByName(), self.SV_port_by_name)

    # Auto variables for struct ports
    #
    class StructPortAutoVars(StructTop):
        @build
        def build_all(s):
            s.lo_adder = Adder()
            s.hi_adder = Adder()
            s.carry = Logic()
            s.lo_adder.in_ @= cat(s.in1[:8], s.in2[:8], b1(0))
            cat(s.carry, s.sum[:8])[:] @= s.lo_adder.out
            s.hi_adder.in_ @= cat(s.in1[8:], s.in2[8:], s.carry)
            cat(s.cout, s.sum[8:])[:] @= s.hi_adder.out

    SV_auto_vars = (
        "module StructPortAutoVars(\n"
        "  input  [15:0] in1,\n"
        "                in2,\n"
        "  output [15:0] sum,\n"
        "  output        cout\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __sum;\n"
        "  logic        __cout;\n"
        "\n"
        "  // Adder lo_adder\n"
        "  // s.lo_adder = Adder()\n"
        "  AddIn        __lo_adder__in_;\n"
        "  Sum          __lo_adder__out;\n"
        "  Adder lo_adder (\n"
        "    .in_ (__lo_adder__in_),\n"
        "    .out (__lo_adder__out)\n"
        "  );\n"
        "\n"
        "  // Adder hi_adder\n"
        "  // s.hi_adder = Adder()\n"
        "  AddIn        __hi_adder__in_;\n"
        "  Sum          __hi_adder__out;\n"
        "  Adder hi_adder (\n"
        "    .in_ (__hi_adder__in_),\n"
        "    .out (__hi_adder__out)\n"
        "  );\n"
        "\n"
        "  logic        carry;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __lo_adder__in_ = /*cast(bit)*/{in1[7:0], in2[7:0], 1'h0};\n"
        "  wire  [8:0]  _GEN = /*cast(bit[8:0])*/__lo_adder__out;\n"
        "  assign {carry, __sum[7:0]} = _GEN;\n"
        "  assign __hi_adder__in_ = /*cast(bit)*/{in1[15:8], in2[15:8], "
        "carry};\n"
        "  wire  [8:0]  _GEN_0 = /*cast(bit[8:0])*/__hi_adder__out;\n"
        "  assign {__cout, __sum[15:8]} = _GEN_0;\n"
        "\n"
        "  assign sum = __sum;\n"
        "  assign cout = __cout;\n"
        "endmodule\n"
    )

    def test_struct_port_auto_vars(self):
        self.simulate(self.StructPortAutoVars(), self.TV)
        self.translate(self.StructPortAutoVars(), self.SV_auto_vars)

    # Access struct port fields.
    #
    class StructPortField(StructTop):
        @build
        def build_all(s):
            s.lo_adder = Adder()
            s.hi_adder = Adder()

            s.lo_adder.in_.a @= s.in1[:8]
            s.lo_adder.in_.b @= s.in2[:8]
            s.lo_adder.in_.cin @= 0
            s.sum[:8] @= s.lo_adder.out.sum
            s.hi_adder.in_.a @= s.in1[8:]
            s.hi_adder.in_.b @= s.in2[8:]
            s.hi_adder.in_.cin @= s.lo_adder.out.cout
            s.sum[8:] @= s.hi_adder.out.sum
            s.cout @= s.hi_adder.out.cout

    SV_port_field = (
        "module StructPortField(\n"
        "  input  [15:0] in1,\n"
        "                in2,\n"
        "  output [15:0] sum,\n"
        "  output        cout\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __sum;\n"
        "  logic        __cout;\n"
        "\n"
        "  // Adder lo_adder\n"
        "  // s.lo_adder = Adder()\n"
        "  AddIn        __lo_adder__in_;\n"
        "  Sum          __lo_adder__out;\n"
        "  Adder lo_adder (\n"
        "    .in_ (__lo_adder__in_),\n"
        "    .out (__lo_adder__out)\n"
        "  );\n"
        "\n"
        "  // Adder hi_adder\n"
        "  // s.hi_adder = Adder()\n"
        "  AddIn        __hi_adder__in_;\n"
        "  Sum          __hi_adder__out;\n"
        "  Adder hi_adder (\n"
        "    .in_ (__hi_adder__in_),\n"
        "    .out (__hi_adder__out)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __lo_adder__in_.a = in1[7:0];\n"
        "  assign __lo_adder__in_.b = in2[7:0];\n"
        "  assign __lo_adder__in_.cin = 1'h0;\n"
        "  assign __sum[7:0] = __lo_adder__out.sum;\n"
        "  assign __hi_adder__in_.a = in1[15:8];\n"
        "  assign __hi_adder__in_.b = in2[15:8];\n"
        "  assign __hi_adder__in_.cin = __lo_adder__out.cout;\n"
        "  assign __sum[15:8] = __hi_adder__out.sum;\n"
        "  assign __cout = __hi_adder__out.cout;\n"
        "\n"
        "  assign sum = __sum;\n"
        "  assign cout = __cout;\n"
        "endmodule\n"
    )

    def test_struct_port_field(self):
        self.simulate(self.StructPortField(), self.TV)
        self.translate(self.StructPortField(), self.SV_port_field)

    # Mixed packed struct port connections
    #
    class StructPortMixed(StructTop):
        @build
        def build_all(s):
            s.lo_in = AddIn()
            s.lo_in @= cat(s.in1[:8], s.in2[:8], b1(0))
            s.lo_adder = Adder(s.lo_in)
            s.hi_in = AddIn()
            s.hi_in @= cat(s.in1[8:], s.in2[8:], s.lo_adder.out.cout)
            s.hi_adder = Adder(in_=s.hi_in)
            s.sum @= cat(s.hi_adder.out.sum, s.lo_adder.out.sum)
            s.cout @= s.hi_adder.out.cout

    SV_port_mixed = (
        "module StructPortMixed(\n"
        "  input  [15:0] in1,\n"
        "                in2,\n"
        "  output [15:0] sum,\n"
        "  output        cout\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __sum;\n"
        "  logic        __cout;\n"
        "\n"
        "  AddIn        lo_in;\n"
        "\n"
        "  // Adder lo_adder\n"
        "  // s.lo_adder = Adder(s.lo_in)\n"
        "  Sum          __lo_adder__out;\n"
        "  Adder lo_adder (\n"
        "    .in_ (lo_in),\n"
        "    .out (__lo_adder__out)\n"
        "  );\n"
        "\n"
        "  AddIn        hi_in;\n"
        "\n"
        "  // Adder hi_adder\n"
        "  // s.hi_adder = Adder(in_=s.hi_in)\n"
        "  Sum          __hi_adder__out;\n"
        "  Adder hi_adder (\n"
        "    .in_ (hi_in),\n"
        "    .out (__hi_adder__out)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign lo_in = /*cast(bit)*/{in1[7:0], in2[7:0], 1'h0};\n"
        "  assign hi_in = /*cast(bit)*/{in1[15:8], in2[15:8], "
        "__lo_adder__out.cout};\n"
        "  assign __sum = {__hi_adder__out.sum, __lo_adder__out.sum};\n"
        "  assign __cout = __hi_adder__out.cout;\n"
        "\n"
        "\n"
        "  assign sum = __sum;\n"
        "  assign cout = __cout;\n"
        "endmodule\n"
    )

    def test_struct_port_mixed(self):
        self.simulate(self.StructPortMixed(), self.TV)
        self.translate(self.StructPortMixed(), self.SV_port_mixed)

    # Connect struct ports to submodule struct ports.
    #
    class PortToSubPort(StructTop):
        class AdderHiLo(RawModule):
            @build
            def build_all(s):
                s.in1 = AddIn().input()
                s.in2 = AddIn().input()
                s.sum1 = Sum().output()
                s.sum2 = Sum().output()
                s.lo_adder = Adder(in_=s.in1, out=s.sum1)
                s.hi_adder = Adder(in_=s.in2, out=s.sum2)

        @build
        def build_all(s):
            s.lo_in = AddIn()
            s.lo_in @= cat(s.in1[:8], s.in2[:8], b1(0))
            s.hi_in = AddIn()
            s.hi_in @= cat(s.in1[8:], s.in2[8:], b1(0))
            s.adder = s.AdderHiLo(in1=s.lo_in, in2=s.hi_in)
            s.cadd_in = AddIn()
            s.cadd_in @= cat(s.adder.sum2.sum, b8(0), s.adder.sum1.cout)
            s.cadder = Adder(in_=s.cadd_in)
            s.sum @= cat(s.cadder.out.sum, s.adder.sum1.sum)
            s.cout @= s.adder.sum2.cout  # not accurate, but it's just a test

    SV_adder_hi_lo = (
        "module AdderHiLo(\n"
        "  input  AddIn in1,\n"
        "               in2,\n"
        "  output Sum   sum1,\n"
        "               sum2\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  Sum __sum1;\n"
        "  Sum __sum2;\n"
        "\n"
        "  // Adder lo_adder\n"
        "  // s.lo_adder = Adder(in_=s.in1, out=s.sum1)\n"
        "  Adder lo_adder (\n"
        "    .in_ (in1),\n"
        "    .out (__sum1)\n"
        "  );\n"
        "\n"
        "  // Adder hi_adder\n"
        "  // s.hi_adder = Adder(in_=s.in2, out=s.sum2)\n"
        "  Adder hi_adder (\n"
        "    .in_ (in2),\n"
        "    .out (__sum2)\n"
        "  );\n"
        "\n"
        "  assign sum1 = __sum1;\n"
        "  assign sum2 = __sum2;\n"
        "endmodule\n"
    )
    SV_port_to_sub_port = (
        "module PortToSubPort(\n"
        "  input  [15:0] in1,\n"
        "                in2,\n"
        "  output [15:0] sum,\n"
        "  output        cout\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __sum;\n"
        "  logic        __cout;\n"
        "\n"
        "  AddIn        lo_in;\n"
        "  AddIn        hi_in;\n"
        "\n"
        "  // AdderHiLo adder\n"
        "  // s.adder = s.AdderHiLo(in1=s.lo_in, in2=s.hi_in)\n"
        "  Sum          __adder__sum1;\n"
        "  Sum          __adder__sum2;\n"
        "  AdderHiLo adder (\n"
        "    .in1  (lo_in),\n"
        "    .in2  (hi_in),\n"
        "    .sum1 (__adder__sum1),\n"
        "    .sum2 (__adder__sum2)\n"
        "  );\n"
        "\n"
        "  AddIn        cadd_in;\n"
        "\n"
        "  // Adder cadder\n"
        "  // s.cadder = Adder(in_=s.cadd_in)\n"
        "  Sum          __cadder__out;\n"
        "  Adder cadder (\n"
        "    .in_ (cadd_in),\n"
        "    .out (__cadder__out)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign lo_in = /*cast(bit)*/{in1[7:0], in2[7:0], 1'h0};\n"
        "  assign hi_in = /*cast(bit)*/{in1[15:8], in2[15:8], 1'h0};\n"
        "  assign cadd_in = /*cast(bit)*/{__adder__sum2.sum, 8'h0, "
        "__adder__sum1.cout};\n"
        "  assign __sum = {__cadder__out.sum, __adder__sum1.sum};\n"
        "  assign __cout = __adder__sum2.cout;\n"
        "\n"
        "\n"
        "  assign sum = __sum;\n"
        "  assign cout = __cout;\n"
        "endmodule\n"
    )

    def test_struct_port_to_struct_port(self):
        self.simulate(self.PortToSubPort(), self.TV)
        self.translate(self.PortToSubPort(), self.SV_adder_hi_lo)
        self.translate(self.PortToSubPort(), self.SV_port_to_sub_port)

    # Connect submodule struct ports to submodule struct ports.
    #
    class SubPortToSubPort(StructTop):
        @build
        def build_all(s):
            s.lo_in = AddIn()
            s.buffer_add_in = BufferAddIn(in_=s.lo_in)
            # from port struct
            s.lo_adder = Adder(in_=s.buffer_add_in.out)
            s.buffer_sum = BufferSum()
            # to port struct
            s.hi_adder = Adder(out=s.buffer_sum.in_)
            # port struct field
            s.buffer_lo_sum = Buffer8(in_=s.lo_adder.out.sum)
            s.buffer_hi_b = Buffer8(in_=s.in2[8:], out=s.hi_adder.in_.b)

            s.lo_in @= cat(s.in1[:8], s.in2[:8], b1(0))
            s.hi_adder.in_.a @= s.in1[8:]
            s.hi_adder.in_.cin @= s.lo_adder.out.cout
            s.sum @= cat(s.buffer_sum.out.sum, s.buffer_lo_sum.out)
            s.cout @= s.buffer_sum.out.cout

    SV_sub_port_to_sub_port = (
        "module SubPortToSubPort(\n"
        "  input  [15:0] in1,\n"
        "                in2,\n"
        "  output [15:0] sum,\n"
        "  output        cout\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __sum;\n"
        "  logic        __cout;\n"
        "\n"
        "  AddIn        lo_in;\n"
        "\n"
        "  // BufferAddIn buffer_add_in\n"
        "  // s.buffer_add_in = BufferAddIn(in_=s.lo_in)\n"
        "  AddIn        __buffer_add_in__out;\n"
        "  BufferAddIn buffer_add_in (\n"
        "    .in_ (lo_in),\n"
        "    .out (__buffer_add_in__out)\n"
        "  );\n"
        "\n"
        "  // Adder lo_adder\n"
        "  // s.lo_adder = Adder(in_=s.buffer_add_in.out)\n"
        "  Sum          __lo_adder__out;\n"
        "  Adder lo_adder (\n"
        "    .in_ (__buffer_add_in__out),\n"
        "    .out (__lo_adder__out)\n"
        "  );\n"
        "\n"
        "  // BufferSum buffer_sum\n"
        "  // s.buffer_sum = BufferSum()\n"
        "  Sum          __buffer_sum__in_;\n"
        "  Sum          __buffer_sum__out;\n"
        "  BufferSum buffer_sum (\n"
        "    .in_ (__buffer_sum__in_),\n"
        "    .out (__buffer_sum__out)\n"
        "  );\n"
        "\n"
        "  // Adder hi_adder\n"
        "  // s.hi_adder = Adder(out=s.buffer_sum.in_)\n"
        "  AddIn        __hi_adder__in_;\n"
        "  Adder hi_adder (\n"
        "    .in_ (__hi_adder__in_),\n"
        "    .out (__buffer_sum__in_)\n"
        "  );\n"
        "\n"
        "  // Buffer8 buffer_lo_sum\n"
        "  // s.buffer_lo_sum = Buffer8(in_=s.lo_adder.out.sum)\n"
        "  logic [7:0]  __buffer_lo_sum__out;\n"
        "  Buffer8 buffer_lo_sum (\n"
        "    .in_ (__lo_adder__out.sum),\n"
        "    .out (__buffer_lo_sum__out)\n"
        "  );\n"
        "\n"
        "  // Buffer8 buffer_hi_b\n"
        "  // s.buffer_hi_b = Buffer8(in_=s.in2[8:], out=s.hi_adder.in_.b)\n"
        "  Buffer8 buffer_hi_b (\n"
        "    .in_ (in2[15:8]),\n"
        "    .out (__hi_adder__in_.b)\n"
        "  );\n"
        "\n"
        "\n"
        "  // @build build_all()\n"
        "  assign lo_in = /*cast(bit)*/{in1[7:0], in2[7:0], 1'h0};\n"
        "  assign __hi_adder__in_.a = in1[15:8];\n"
        "  assign __hi_adder__in_.cin = __lo_adder__out.cout;\n"
        "  assign __sum = {__buffer_sum__out.sum, __buffer_lo_sum__out};\n"
        "  assign __cout = __buffer_sum__out.cout;\n"
        "\n"
        "  assign sum = __sum;\n"
        "  assign cout = __cout;\n"
        "endmodule\n"
    )

    def test_struct_sub_port_to_struct_port(self):
        self.simulate(self.SubPortToSubPort(), self.TV)
        self.translate(self.SubPortToSubPort(), self.SV_sub_port_to_sub_port)


# Test casting for packed struct ports.
class TestStructPortCast(BaseTestCase):
    class StructTop(RawModule):
        @build
        def ports(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.sum = Output(8)
            s.cout = Output()

    class IO(IOStruct):
        in1 = Input(8)
        in2 = Input(8)
        sum = Output(8)
        cout = Output()

    # Cast input peers for struct ports.
    #
    class CastInPort(StructTop):
        class Buffer(RawModule):
            @build
            def build_all(s):
                s.data_in = Input(17)
                s.data_out = Output(17)
                s.data_out @= s.data_in

        class HiLo(PackedStruct):
            hi_lo = Logic(16)
            cin = Logic()

        @build
        def build_all(s):
            # vec -> struct input
            s.add_in_vec = Logic(17)
            s.add_in_vec @= cat(s.in1, s.in2, FALSE)
            s.adder1 = Adder(s.add_in_vec)
            s.sum @= s.adder1.out.sum
            s.cout @= s.adder1.out.cout

            # int -> struct input
            s.adder2 = Adder(0)

            # struct -> vec input
            s.add_in_struct = AddIn()
            s.add_in_struct @= s.add_in_vec
            s.buffer = s.Buffer(data_in=s.add_in_struct)

            # different struct -> struct input
            s.hi_lo = s.HiLo()
            s.hi_lo @= s.add_in_vec
            s.adder3 = Adder(in_=s.hi_lo)

    TV_cast_port = [
        IO(),
        (0x0, 0x0, 0x0, 0),
        (0x12, 0x34, 0x46, 0),
        (0x0, 0x7F, 0x7F, 0),
        (0x7F, 0x0, 0x7F, 0),
        (0x7F, 0x1, 0x80, 0),
        (0x80, 0x0, 0x80, 1),  # sign extension
        (0xFF, 0xFF, 0xFE, 1),
    ]
    SV_cast_in_port = (
        "module CastInPort(\n"
        "  input  [7:0] in1,\n"
        "               in2,\n"
        "  output [7:0] sum,\n"
        "  output       cout\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0]  __sum;\n"
        "  logic        __cout;\n"
        "\n"
        "  logic [16:0] add_in_vec;\n"
        "\n"
        "  // Adder adder1\n"
        "  // s.adder1 = Adder(s.add_in_vec)\n"
        "  Sum          __adder1__out;\n"
        "  Adder adder1 (\n"
        "    .in_ (add_in_vec),\n"
        "    .out (__adder1__out)\n"
        "  );\n"
        "\n"
        "  // Adder adder2\n"
        "  // s.adder2 = Adder(0)\n"
        "  Sum          __adder2__out;\n"
        "  Adder adder2 (\n"
        "    .in_ (17'h0),\n"
        "    .out (__adder2__out)\n"
        "  );\n"
        "\n"
        "  AddIn        add_in_struct;\n"
        "\n"
        "  // Buffer buffer\n"
        "  // s.buffer = s.Buffer(data_in=s.add_in_struct)\n"
        "  logic [16:0] __buffer__data_out;\n"
        "  Buffer buffer (\n"
        "    .data_in  (add_in_struct),\n"
        "    .data_out (__buffer__data_out)\n"
        "  );\n"
        "\n"
        "  HiLo         hi_lo;\n"
        "\n"
        "  // Adder adder3\n"
        "  // s.adder3 = Adder(in_=s.hi_lo)\n"
        "  Sum          __adder3__out;\n"
        "  Adder adder3 (\n"
        "    .in_ (hi_lo),\n"
        "    .out (__adder3__out)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign add_in_vec = {in1, in2, 1'h0};\n"
        "  assign __sum = __adder1__out.sum;\n"
        "  assign __cout = __adder1__out.cout;\n"
        "  assign add_in_struct = /*cast(bit)*/add_in_vec;\n"
        "  assign hi_lo = /*cast(bit)*/add_in_vec;\n"
        "\n"
        "\n"
        "  assign sum = __sum;\n"
        "  assign cout = __cout;\n"
        "endmodule\n"
    )

    def test_cast_in_port(self):
        self.simulate(self.CastInPort(), self.TV_cast_port)
        self.translate(self.CastInPort(), self.SV_cast_in_port)

    # Cast output peers for struct ports.
    #
    class CastOutPort(StructTop):
        class Buffer(RawModule):
            @build
            def build_all(s):
                s.data_in = Input(9)
                s.data_out = Output(9)
                s.data_out @= s.data_in

        class HiLo(PackedStruct):
            hi = Logic(4)
            lo = Logic(4)
            cin = Logic()

        @build
        def build_all(s):
            s.add_in = AddIn()
            s.add_in @= cat(s.in1, s.in2, FALSE)

            # struct output -> vec
            s.sum_vec = Logic(9)
            s.adder1 = Adder(in_=s.add_in, out=s.sum_vec)
            s.sum @= s.sum_vec[:8]
            s.cout @= s.sum_vec[8]

            # vec output -> struct
            s.sum_struct = Sum()
            s.buffer = s.Buffer(data_in=s.sum_vec, data_out=s.sum_struct)

            # struct output -> different struct
            s.hi_lo = s.HiLo()
            s.adder2 = Adder(in_=s.add_in, out=s.hi_lo)

    SV_cast_out_port = (
        "module CastOutPort(\n"
        "  input  [7:0] in1,\n"
        "               in2,\n"
        "  output [7:0] sum,\n"
        "  output       cout\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [7:0] __sum;\n"
        "  logic       __cout;\n"
        "\n"
        "  AddIn       add_in;\n"
        "  logic [8:0] sum_vec;\n"
        "\n"
        "  // Adder adder1\n"
        "  // s.adder1 = Adder(in_=s.add_in, out=s.sum_vec)\n"
        "  Sum         __adder1__out;\n"
        "  Adder adder1 (\n"
        "    .in_ (add_in),\n"
        "    .out (__adder1__out)\n"
        "  );\n"
        "  assign sum_vec = /*cast(bit[8:0])*/__adder1__out;\n"
        "\n"
        "  Sum         sum_struct;\n"
        "\n"
        "  // Buffer buffer\n"
        "  // s.buffer = s.Buffer(data_in=s.sum_vec, data_out=s.sum_struct)\n"
        "  logic [8:0] __buffer__data_out;\n"
        "  Buffer buffer (\n"
        "    .data_in  (sum_vec),\n"
        "    .data_out (__buffer__data_out)\n"
        "  );\n"
        "  assign sum_struct = /*cast(bit)*/__buffer__data_out;\n"
        "\n"
        "  HiLo        hi_lo;\n"
        "\n"
        "  // Adder adder2\n"
        "  // s.adder2 = Adder(in_=s.add_in, out=s.hi_lo)\n"
        "  Sum         __adder2__out;\n"
        "  Adder adder2 (\n"
        "    .in_ (add_in),\n"
        "    .out (__adder2__out)\n"
        "  );\n"
        "  assign hi_lo = __adder2__out;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign add_in = /*cast(bit)*/{in1, in2, 1'h0};\n"
        "  assign __sum = sum_vec[7:0];\n"
        "  assign __cout = sum_vec[8];\n"
        "\n"
        "\n"
        "  assign sum = __sum;\n"
        "  assign cout = __cout;\n"
        "endmodule\n"
    )

    def test_cast_out_port(self):
        self.simulate(self.CastOutPort(), self.TV_cast_port)
        self.translate(self.CastOutPort(), self.SV_cast_out_port)


class Inner(PackedStruct):
    a = Logic(4)
    b = Logic(4)


class Outer(PackedStruct):
    inner = Inner()
    c = Logic(8)


# Test nested packed struct.
class TestStructNested(BaseTestCase):
    class StructTop(RawModule):
        @build
        def ports(s):
            s.in_ = Input(16)
            s.out = Output(16)

    class IO(IOStruct):
        in_ = Input(16)
        out = Output(16)

    # Field access to nested packed struct
    #
    class NestedField(StructTop):
        @build
        def build_all(s):
            s.ps1 = Outer()
            s.ps2 = Outer()
            s.ps1 @= s.in_
            s.ps2.inner.a @= s.ps1.inner.b
            s.ps2.inner.b[:] @= s.ps1.inner.a[0, 4]
            s.ps2.c @= s.ps1.c
            s.out @= s.ps2

    TV_nested_field = [IO(), (0x1234, 0x2134)]
    SV_nested_field = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed {logic [3:0] a; logic [3:0] b; } Inner;\n"
        "  typedef struct packed {Inner inner; logic [7:0] c; } Outer;\n"
        "`endif // _TYPESCOPE_global\n"
        "module NestedField(\n"
        "  input  [15:0] in_,\n"
        "  output [15:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __out;\n"
        "\n"
        "  Outer        ps1;\n"
        "  Outer        ps2;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign ps1 = /*cast(bit)*/in_;\n"
        "  assign ps2.inner.a = ps1.inner.b;\n"
        "  assign ps2.inner.b[3:0] = ps1.inner.a[0 +: 4];\n"
        "  assign ps2.c = ps1.c;\n"
        "  assign __out = /*cast(bit[15:0])*/ps2;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_nested_field(self):
        self.simulate(self.NestedField(), self.TV_nested_field)
        self.translate(self.NestedField(), self.SV_nested_field)

    # Packed access to nested packed struct
    #
    class NestedPacked(StructTop):
        @build
        def build_all(s):
            s.ps1 = Outer()
            s.ps2 = Outer()
            s.tmp = Logic(8)
            s.ps1 @= s.in_
            s.ps2.inner @= s.ps1.c
            s.ps2.c @= cat(s.ps1.inner.b, s.ps1.inner.a)
            s.out @= cat(s.tmp, s.ps2.c)

        @comb
        def update(s):
            s.tmp /= s.ps2.inner

    TV_nested_packed = [IO(), (0x1234, 0x3421)]
    SV_nested_packed = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed {logic [3:0] a; logic [3:0] b; } Inner;\n"
        "  typedef struct packed {Inner inner; logic [7:0] c; } Outer;\n"
        "`endif // _TYPESCOPE_global\n"
        "module NestedPacked(\n"
        "  input  [15:0] in_,\n"
        "  output [15:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __out;\n"
        "\n"
        "  Outer        ps1;\n"
        "  Outer        ps2;\n"
        "  logic [7:0]  tmp;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign ps1 = /*cast(bit)*/in_;\n"
        "  assign ps2.inner = /*cast(bit)*/ps1.c;\n"
        "  assign ps2.c = {ps1.inner.b, ps1.inner.a};\n"
        "  assign __out = {tmp, ps2.c};\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb\n"
        "    tmp = /*cast(bit[7:0])*/ps2.inner;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_nested_packed(self):
        self.simulate(self.NestedPacked(), self.TV_nested_packed)
        self.translate(self.NestedPacked(), self.SV_nested_packed)

    # Field and packed part-select of nested packed struct
    #
    class NestedPart(StructTop):
        @build
        def build_all(s):
            s.ps1 = Outer()
            s.ps2 = Outer()
            s.ps1 @= s.in_
            # packed part-select, `struct.struct[] @= ...` is invalid.
            s.ps2.inner.a @= s.ps1.inner[0, 4]
            # field part-select
            s.ps2.inner.b[3, -4] @= s.ps1.inner.a[0, 4]
            s.ps2.c[:] @= cat(s.ps1.c[:4], s.ps1.c[4:])
            s.out @= s.ps2

    TV_nested_part = [IO(), (0x1234, 0x2143)]
    SV_nested_part = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef struct packed {logic [3:0] a; logic [3:0] b; } Inner;\n"
        "  typedef struct packed {Inner inner; logic [7:0] c; } Outer;\n"
        "`endif // _TYPESCOPE_global\n"
        "module NestedPart(\n"
        "  input  [15:0] in_,\n"
        "  output [15:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [15:0] __out;\n"
        "\n"
        "  Outer        ps1;\n"
        "  Outer        ps2;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign ps1 = /*cast(bit)*/in_;\n"
        "  wire  [7:0]  _GEN = /*cast(bit[7:0])*/ps1.inner;\n"
        "  assign ps2.inner.a = _GEN[0 +: 4];\n"
        "  assign ps2.inner.b[3 -: 4] = ps1.inner.a[0 +: 4];\n"
        "  assign ps2.c[7:0] = {ps1.c[3:0], ps1.c[7:4]};\n"
        "  assign __out = /*cast(bit[15:0])*/ps2;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_nested_part(self):
        self.simulate(self.NestedPart(), self.TV_nested_part)
        self.translate(self.NestedPart(), self.SV_nested_part)
