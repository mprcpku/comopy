# Tests for SPYRE expression: function calls
#

import pytest

from comopy import *
from comopy.bits import b4, b8


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(ir_config=IRConfig.debug()):
        yield


# Bits properties
#

# Bits.S is tested in expr_shift_test and expr_compare_test.

# Bits width
class TestBitsW(BaseTestCase):
    class BitsWidth(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(8)
            s.out = Output(8)

    class IO(IOStruct):
        in_ = Input(8)
        out = Output(8)

    class VecW(BitsWidth):
        @comb
        def update(s):
            s.out /= s.in_[s.in_.W - 1, -8]

    TV_vec = [IO(), (0x00, 0x00), (0xAB, 0xAB)]
    SV_vec = (
        "  // @comb update()\n"
        "  reg   [31:0] _GEN;\n"
        "  always_comb begin\n"
        "    _GEN = $bits(in_);\n"
        "    __out = in_[_GEN - 1 -: 8];\n"
        "  end // always_comb"
    )

    def test_vec(self):
        self.simulate(self.VecW(), self.TV_vec)
        self.translate(self.VecW(), self.SV_vec)

    class BitsW(BitsWidth):
        @comb
        def update(s):
            s.out /= b4(0xF).W

    TV_bits = [IO(), (None, 4)]
    SV_bits = (
        "  // @comb update()\n"
        "  reg   [31:0] _GEN;\n"
        "  always_comb begin\n"
        "    _GEN = $bits(4'hF);\n"
        "    __out = _GEN;\n"
        "  end // always_comb"
    )

    def test_bits(self):
        self.simulate(self.BitsW(), self.TV_bits)
        self.translate(self.BitsW(), self.SV_bits)

    class ExprW(BitsWidth):
        @comb
        def update(s):
            s.out /= (s.in_ & b8(0xFF)).W

    TV_expr = [IO(), (0x00, 8), (0xAB, 8)]
    SV_expr = (
        "  // @comb update()\n"
        "  reg   [31:0] _GEN;\n"
        "  always_comb begin\n"
        "    _GEN = $bits(in_ & 8'hFF);\n"
        "    __out = _GEN;\n"
        "  end // always_comb"
    )

    def test_expr(self):
        self.simulate(self.ExprW(), self.TV_expr)
        self.translate(self.ExprW(), self.SV_expr)

    class StructW(BitsWidth):
        class AddIn(PackedStruct):
            a = Logic(8)
            b = Logic(8)
            cin = Logic()

        @build
        def declare(s):
            s.add_in = s.AddIn()
            s.add_in @= cat(s.in_, s.in_, FALSE)

        @comb
        def update(s):
            s.out /= s.add_in.W

    TV_struct = [IO(), (None, 17)]
    SV_struct = (
        "  // @comb update()\n"
        "  wire  [16:0] _GEN = /*cast(bit[16:0])*/add_in;\n"
        "  reg   [31:0] _GEN_0;\n"
        "  always_comb begin\n"
        "    _GEN_0 = $bits(_GEN);\n"
        "    __out = _GEN_0;\n"
        "  end // always_comb"
    )

    def test_struct(self):
        self.simulate(self.StructW(), self.TV_struct)
        self.translate(self.StructW(), self.SV_struct)

    class IndexW(BitsWidth):
        @comb
        def update(s):
            s.out /= s.in_[s.in_.W - 1] ** 8

    TV_index = [IO(), (0x00, 0), (0xAB, 0xFF)]
    SV_index = (
        "  // @comb update()\n"
        "  reg   [31:0] _GEN;\n"
        "  always_comb begin\n"
        "    _GEN = $bits(in_);\n"
        "    __out = {8{in_[_GEN - 1]}};\n"
        "  end // always_comb"
    )

    def test_index(self):
        self.simulate(self.IndexW(), self.TV_index)
        self.translate(self.IndexW(), self.SV_index)

    class SliceW(BitsWidth):
        @comb
        def update(s):
            s.out /= s.in_[: s.in_.W]

    TV_slice = [IO(), (0x00, 0x00), (0xAB, 0xAB)]
    SV_slice = (
        "  // @comb update()\n"
        "  reg   [31:0] _GEN;\n"
        "  always_comb begin\n"
        "    _GEN = $bits(in_);\n"
        "    __out = in_[_GEN - 1 : 0];\n"
        "  end // always_comb"
    )

    def test_slice(self):
        self.simulate(self.SliceW(), self.TV_slice)
        self.translate(self.SliceW(), self.SV_slice)

    class PartSelBaseW(BitsWidth):
        @comb
        def update(s):
            s.out /= s.in_[s.in_.W - 1, -8]

    TV_part_sel_base = [IO(), (0x00, 0x00), (0xAB, 0xAB)]
    SV_part_sel_base = (
        "  // @comb update()\n"
        "  reg   [31:0] _GEN;\n"
        "  always_comb begin\n"
        "    _GEN = $bits(in_);\n"
        "    __out = in_[_GEN - 1 -: 8];\n"
        "  end // always_comb"
    )

    def test_part_sel(self):
        self.simulate(self.PartSelBaseW(), self.TV_part_sel_base)
        self.translate(self.PartSelBaseW(), self.SV_part_sel_base)

    class PartSelWidthW(BitsWidth):
        @comb
        def update(s):
            s.out /= s.in_[0, s.in_.W]

    TV_part_sel_width = [IO(), (0x00, 0x00), (0xAB, 0xAB)]
    SV_part_sel_width = (
        "  // @comb update()\n"
        "  reg   [31:0] _GEN;\n"
        "  always_comb begin\n"
        "    _GEN = $bits(in_);\n"
        "    __out = in_[0 +: _GEN];\n"
        "  end // always_comb"
    )

    def test_part_sel_width(self):
        self.simulate(self.PartSelWidthW(), self.TV_part_sel_width)
        self.translate(self.PartSelWidthW(), self.SV_part_sel_width)


# Bits sign bit
class TestBitsN(BaseTestCase):
    class BitsSign(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(8)
            s.out = Output()

    class IO(IOStruct):
        in_ = Input(8)
        out = Output()

    class VecN(BitsSign):
        @comb
        def update(s):
            s.out /= s.in_.N

    TV_vec = [IO(), (0x00, 0), (0x80, 1), (0x7F, 0)]
    SV_vec = (
        "  // @comb update()\n"
        "  reg   [31:0] _GEN;\n"
        "  always_comb begin\n"
        "    _GEN = $bits(in_);\n"
        "    __out = in_[_GEN - 1];\n"
        "  end // always_comb"
    )

    def test_vec(self):
        self.simulate(self.VecN(), self.TV_vec)
        self.translate(self.VecN(), self.SV_vec)

    class BitsN(BitsSign):
        @comb
        def update(s):
            s.out /= b4(0xF).N

    TV_bits = [IO(), (None, 1)]
    SV_bits = (
        "  // @comb update()\n"
        "  wire  [3:0]  _GEN = 4'hF;\n"
        "  reg   [31:0] _GEN_0;\n"
        "  always_comb begin\n"
        "    _GEN_0 = $bits(_GEN);\n"
        "    __out = _GEN[_GEN_0 - 1];\n"
        "  end // always_comb"
    )

    def test_bits(self):
        self.simulate(self.BitsN(), self.TV_bits)
        self.translate(self.BitsN(), self.SV_bits)

    class ExprN(BitsSign):
        @comb
        def update(s):
            s.out /= (s.in_ & b8(0xFF)).N

    TV_expr = [IO(), (0x00, 0), (0x80, 1), (0x7F, 0)]
    SV_expr = (
        "  // @comb update()\n"
        "  wire  [7:0]  _GEN = in_ & 8'hFF;\n"
        "  reg   [31:0] _GEN_0;\n"
        "  always_comb begin\n"
        "    _GEN_0 = $bits(_GEN);\n"
        "    __out = _GEN[_GEN_0 - 1];\n"
        "  end // always_comb"
    )

    def test_expr(self):
        self.simulate(self.ExprN(), self.TV_expr)
        self.translate(self.ExprN(), self.SV_expr)

    class StructN(BitsSign):
        class AddIn(PackedStruct):
            a = Logic(8)
            b = Logic(8)
            cin = Logic()

        @build
        def declare(s):
            s.add_in = s.AddIn()
            s.add_in @= cat(s.in_, s.in_, FALSE)
            s.out @= s.add_in.N

    TV_struct = [IO(), (0x12, 0), (0xAB, 1)]
    SV_struct = (
        "  AddIn        add_in;\n"
        "\n"
        "  // @build declare()\n"
        "  assign add_in = /*cast(bit)*/{in_, in_, 1'h0};\n"
        "  wire  [16:0] _GEN = /*cast(bit[16:0])*/add_in;\n"
        "  assign __out = _GEN[$bits(_GEN) - 1];"
    )

    def test_struct(self):
        self.simulate(self.StructN(), self.TV_struct)
        self.translate(self.StructN(), self.SV_struct)


# Bits reduction: All one (reduction AND)
class TestBitsAO(BaseTestCase):
    class Reduce(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(8)
            s.out = Output()

    class IO(IOStruct):
        in_ = Input(8)
        out = Output()

    class VecAO(Reduce):
        @comb
        def update(s):
            s.out /= s.in_.AO

    TV_vec = [IO(), (0xAB, 0), (0xFF, 1)]
    SV_vec = "    __out = &in_;\n"

    def test_vec(self):
        self.simulate(self.VecAO(), self.TV_vec)
        self.translate(self.VecAO(), self.SV_vec)

    class BitsAO(Reduce):
        @comb
        def update(s):
            s.out /= (b4(0xF) ^ b4(0xB)).AO

    TV_bits = [IO(), (None, 0)]
    SV_bits = "    __out = &(4'hF ^ 4'hB);\n"

    def test_bits(self):
        self.simulate(self.BitsAO(), self.TV_bits)
        self.translate(self.BitsAO(), self.SV_bits)

    class ExprAO(Reduce):
        @comb
        def update(s):
            s.out /= (s.in_ & b8(0xFF)).AO

    TV_expr = [IO(), (0xAB, 0), (0xFF, 1)]
    SV_expr = "    __out = &(in_ & 8'hFF);\n"

    def test_expr(self):
        self.simulate(self.ExprAO(), self.TV_expr)
        self.translate(self.ExprAO(), self.SV_expr)

    class StructAO(Reduce):
        class AddIn(PackedStruct):
            a = Logic(8)
            b = Logic(8)
            cin = Logic()

        @build
        def declare(s):
            s.add_in = s.AddIn()
            s.add_in @= cat(s.in_, s.in_, FALSE)

        @comb
        def update(s):
            s.out /= s.add_in.AO

    TV_struct = [IO(), (0x12, 0), (0xAB, 0)]
    SV_struct = (
        "  // @comb update()\n"
        "  wire  [16:0] _GEN = /*cast(bit[16:0])*/add_in;\n"
        "  always_comb\n"
        "    __out = &_GEN;"
    )

    def test_struct(self):
        self.simulate(self.StructAO(), self.TV_struct)
        self.translate(self.StructAO(), self.SV_struct)


# Bits reduction: Any one (reduction OR)
class TestBitsNZ(BaseTestCase):
    class Reduce(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(8)
            s.out = Output()

    class IO(IOStruct):
        in_ = Input(8)
        out = Output()

    class VecNZ(Reduce):
        @comb
        def update(s):
            s.out /= s.in_.NZ

    TV_vec = [IO(), (0x00, 0), (0xAB, 1)]
    SV_vec = "    __out = |in_;\n"

    def test_vec(self):
        self.simulate(self.VecNZ(), self.TV_vec)
        self.translate(self.VecNZ(), self.SV_vec)

    class BitsNZ(Reduce):
        @comb
        def update(s):
            s.out /= (b4(0xF) & b4(0x0)).NZ

    TV_bits = [IO(), (None, 0)]
    SV_bits = "    __out = |(4'hF & 4'h0);\n"

    def test_bits(self):
        self.simulate(self.BitsNZ(), self.TV_bits)
        self.translate(self.BitsNZ(), self.SV_bits)

    class ExprNZ(Reduce):
        @comb
        def update(s):
            s.out /= (s.in_ & b8(0xFF)).NZ

    TV_expr = [IO(), (0x00, 0), (0xAB, 1)]
    SV_expr = "    __out = |(in_ & 8'hFF);\n"

    def test_expr(self):
        self.simulate(self.ExprNZ(), self.TV_expr)
        self.translate(self.ExprNZ(), self.SV_expr)

    class StructNZ(Reduce):
        class AddIn(PackedStruct):
            a = Logic(8)
            b = Logic(8)
            cin = Logic()

        @build
        def declare(s):
            s.add_in = s.AddIn()
            s.add_in @= cat(s.in_, s.in_, FALSE)

        @comb
        def update(s):
            s.out /= s.add_in.NZ

    TV_struct = [IO(), (0x00, 0), (0xAB, 1)]
    SV_struct = (
        "  // @comb update()\n"
        "  wire  [16:0] _GEN = /*cast(bit[16:0])*/add_in;\n"
        "  always_comb\n"
        "    __out = |_GEN;"
    )

    def test_struct(self):
        self.simulate(self.StructNZ(), self.TV_struct)
        self.translate(self.StructNZ(), self.SV_struct)


# Bits reduction: Parity (reduction XOR)
class TestBitsP(BaseTestCase):
    class Reduce(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(8)
            s.out = Output()

    class IO(IOStruct):
        in_ = Input(8)
        out = Output()

    class VecP(Reduce):
        @comb
        def update(s):
            s.out /= s.in_.P

    TV_vec = [IO(), (0x00, 0), (0x03, 0), (0x07, 1), (0xFF, 0)]
    SV_vec = "    __out = ^in_;\n"

    def test_vec(self):
        self.simulate(self.VecP(), self.TV_vec)
        self.translate(self.VecP(), self.SV_vec)

    class BitsP(Reduce):
        @comb
        def update(s):
            s.out /= (b4(0xF) & b4(0x6)).P

    TV_bits = [IO(), (None, 0)]
    SV_bits = "    __out = ^(4'hF & 4'h6);\n"

    def test_bits(self):
        self.simulate(self.BitsP(), self.TV_bits)
        self.translate(self.BitsP(), self.SV_bits)

    class ExprP(Reduce):
        @comb
        def update(s):
            s.out /= (s.in_ & b8(0x0F)).P

    TV_expr = [IO(), (0x00, 0), (0xF7, 1), (0x0F, 0)]
    SV_expr = "    __out = ^(in_ & 8'hF);\n"

    def test_expr(self):
        self.simulate(self.ExprP(), self.TV_expr)
        self.translate(self.ExprP(), self.SV_expr)

    class StructP(Reduce):
        class AddIn(PackedStruct):
            a = Logic(8)
            b = Logic(8)
            cin = Logic()

        @build
        def declare(s):
            s.add_in = s.AddIn()
            s.add_in @= cat(s.in_, s.in_, FALSE)

        @comb
        def update(s):
            s.out /= s.add_in.P

    TV_struct = [IO(), (0x12, 0), (0xAB, 0)]
    SV_struct = (
        "  // @comb update()\n"
        "  wire  [16:0] _GEN = /*cast(bit[16:0])*/add_in;\n"
        "  always_comb\n"
        "    __out = ^_GEN;"
    )

    def test_struct(self):
        self.simulate(self.StructP(), self.TV_struct)
        self.translate(self.StructP(), self.SV_struct)


# Bits reduction: Zero (reduction NOR)
class TestBitsZ(BaseTestCase):
    class Reduce(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(8)
            s.out = Output()

    class IO(IOStruct):
        in_ = Input(8)
        out = Output()

    class VecZ(Reduce):
        @comb
        def update(s):
            s.out /= s.in_.Z

    TV_vec = [IO(), (0x00, 1), (0xAB, 0)]
    SV_vec = "    __out = in_ == 8'h0;\n"

    def test_vec(self):
        self.simulate(self.VecZ(), self.TV_vec)
        self.translate(self.VecZ(), self.SV_vec)

    class BitsZ(Reduce):
        @comb
        def update(s):
            s.out /= (b4(0xF) & b4(0x0)).Z

    TV_bits = [IO(), (None, 1)]
    SV_bits = "    __out = (4'hF & 4'h0) == 4'h0;\n"

    def test_bits(self):
        self.simulate(self.BitsZ(), self.TV_bits)
        self.translate(self.BitsZ(), self.SV_bits)

    class ExprZ(Reduce):
        @comb
        def update(s):
            s.out /= (s.in_ & b8(0xFF)).Z

    TV_expr = [IO(), (0x00, 1), (0xAB, 0)]
    SV_expr = "    __out = (in_ & 8'hFF) == 8'h0;\n"

    def test_expr(self):
        self.simulate(self.ExprZ(), self.TV_expr)
        self.translate(self.ExprZ(), self.SV_expr)

    class StructZ(Reduce):
        class AddIn(PackedStruct):
            a = Logic(8)
            b = Logic(8)
            cin = Logic()

        @build
        def declare(s):
            s.add_in = s.AddIn()
            s.add_in @= cat(s.in_, s.in_, FALSE)

        @comb
        def update(s):
            s.out /= s.add_in.Z

    TV_struct = [IO(), (0x00, 1), (0xAB, 0)]
    SV_struct = (
        "  // @comb update()\n"
        "  wire  [16:0] _GEN = /*cast(bit[16:0])*/add_in;\n"
        "  always_comb\n"
        "    __out = _GEN == 17'h0;"
    )

    def test_struct(self):
        self.simulate(self.StructZ(), self.TV_struct)
        self.translate(self.StructZ(), self.SV_struct)


# Function calls
#

# b<N>()
class TestBitsConstructor(BaseTestCase):
    class bN(RawModule):
        @build
        def build_all(s):
            s.out = Output(8)

    class IO(IOStruct):
        out = Output(8)

    class ByInt(bN):
        @comb
        def update(s):
            s.out /= b8(0xAB)

    TV_by_int = [IO(), (0xAB,)]
    SV_by_int = "    __out = 8'hAB;\n"

    def test_by_int(self):
        self.simulate(self.ByInt(), self.TV_by_int)
        self.translate(self.ByInt(), self.SV_by_int)

    class ByIntExpr(bN):
        @comb
        def update(s):
            s.out /= b8(0x50 + 0x5B)

    TV_by_int_expr = [IO(), (0xAB,)]
    SV_by_int_expr = "    __out = 8'hAB;\n"

    def test_by_int_expr(self):
        self.simulate(self.ByIntExpr(), self.TV_by_int_expr)
        self.translate(self.ByIntExpr(), self.SV_by_int_expr)


# Bool() is tested in expr_boolean_test.

# Bits.ext()
class TestExtension(BaseTestCase):
    class Ext(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(4)
            s.out = Output(8)

    class IO(IOStruct):
        in_ = Input(4)
        out = Output(8)

    class ZeroExt(Ext):
        @comb
        def update(s):
            s.out /= s.in_.ext(8)

    TV_zext = [IO(), (0xA, 0x0A), (0xF, 0x0F)]
    SV_zext = "    __out = {4'h0, in_};\n"

    def test_zext(self):
        self.simulate(self.ZeroExt(), self.TV_zext)
        self.translate(self.ZeroExt(), self.SV_zext)

    class ZeroExtExpr(Ext):
        @comb
        def update(s):
            s.out /= (s.in_ & b4(0x3)).ext(8)

    TV_zext_expr = [IO(), (0xA, 0x02), (0xF, 0x03)]
    SV_zext_expr = "    __out = {4'h0, in_ & 4'h3};\n"

    def test_zext_expr(self):
        self.simulate(self.ZeroExtExpr(), self.TV_zext_expr)
        self.translate(self.ZeroExtExpr(), self.SV_zext_expr)

    class SignedExt(Ext):
        @comb
        def update(s):
            s.out /= s.in_.S.ext(8)

    TV_sext = [IO(), (0x5, 0x05), (0xA, 0xFA), (0xF, 0xFF)]
    SV_sext = "    __out = {{4{in_[3]}}, in_};\n"

    def test_sext(self):
        self.simulate(self.SignedExt(), self.TV_sext)
        self.translate(self.SignedExt(), self.SV_sext)

    class NestedExt(Ext):
        @comb
        def update(s):
            s.out /= s.in_.S.ext(6).ext(8)

    TV_nested = [IO(), (0x5, 0x05), (0xA, 0x3A), (0xF, 0x3F)]
    SV_nested = "    __out = {2'h0, {{2{in_[3]}}, in_}};\n"

    def test_nested(self):
        self.simulate(self.NestedExt(), self.TV_nested)
        self.translate(self.NestedExt(), self.SV_nested)

    class StructZeroExt(Ext):
        class Small(PackedStruct):
            a = Logic(2)
            b = Logic(2)

        @build
        def declare(s):
            s.st = s.Small()
            s.st @= s.in_

        @comb
        def update(s):
            s.out /= s.st.ext(8)

    TV_struct_zext = [IO(), (0xA, 0x0A), (0xF, 0x0F)]
    SV_struct_zext = (
        "  Small       st;\n"
        "\n"
        "  // @build declare()\n"
        "  assign st = /*cast(bit)*/in_;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb\n"
        "    __out = {4'h0, /*cast(bit[3:0])*/st};"
    )

    def test_struct_zext(self):
        self.simulate(self.StructZeroExt(), self.TV_struct_zext)
        self.translate(self.StructZeroExt(), self.SV_struct_zext)

    class StructSignedExt(Ext):
        class Small(PackedStruct):
            a = Logic(2)
            b = Logic(2)

        @build
        def declare(s):
            s.st = s.Small()
            s.st @= s.in_
            s.out @= s.st.S.ext(8)

    TV_struct_sext = [IO(), (0x5, 0x05), (0xA, 0xFA), (0xF, 0xFF)]
    SV_struct_sext = (
        "  Small       st;\n"
        "\n"
        "  // @build declare()\n"
        "  assign st = /*cast(bit)*/in_;\n"
        "  wire  [3:0] _GEN = /*cast(bit[3:0])*/st;\n"
        "  assign __out = {{4{_GEN[3]}}, _GEN};"
    )

    def test_struct_sext(self):
        self.simulate(self.StructSignedExt(), self.TV_struct_sext)
        self.translate(self.StructSignedExt(), self.SV_struct_sext)
