# Tests for ParamConst
#

import pytest

from comopy.bitvals.bits import Bits, Bits1, SignedBits
from comopy.bitvals.param_const import ParamConst, clog2
from comopy.spyre import LocalParam, ModuleParam, Signal
from comopy.utils import BitsWidthError


def _fake_in_sim(signal: Signal):
    signal._assembled = True
    signal._simulating = True


def test_ParamConst_init():
    x = ParamConst(1)
    assert isinstance(x.param_value, int)
    assert x.param_name == ""
    assert x.param_value == 1
    assert x.overridable is False
    assert x.op == ParamConst.Op.NOP
    assert x.left is None
    assert x.right is None
    assert x.is_expr is False
    assert x.is_literal is True
    assert x.is_intermediate is False
    x.param_name = "X"
    assert x.param_name == "X"
    assert x.is_literal is False
    assert x.is_intermediate is False

    y = ParamConst(Bits(8, 1), "Y", True)
    assert isinstance(y.param_value, Bits)
    assert y.param_name == "Y"
    assert y.param_value == Bits(8, 1)
    assert y.param_value.nbits == 8
    assert y.param_value == 1
    assert y.overridable is True
    assert y.is_expr is False
    assert y.is_literal is False
    assert y.is_intermediate is False

    z = ParamConst("Hello", "Z")
    assert isinstance(z.param_value, str)
    assert z.param_name == "Z"
    assert z.param_value == "Hello"
    assert z.overridable is False
    assert z.is_expr is False
    assert z.is_literal is False
    assert z.is_intermediate is False

    with pytest.raises(TypeError, match=r"Cannot initialize .* with another"):
        ParamConst(x)


def test_ParamConst_int():
    X = ParamConst(42)
    assert int(X) == 42
    Y = ParamConst(Bits(8, 255))
    assert int(Y) == 255

    with pytest.raises(TypeError, match=r"Cannot convert .* to int"):
        int(ParamConst("Hello"))


def test_ParamConst_index():
    s = Signal(8)
    _fake_in_sim(s)
    s /= 0b10101100
    W = ParamConst(4)
    assert s[W] == 0
    assert s[W + 1] == 1
    assert s[:W] == 0b1100
    assert s[W, W - 2] == 0b10

    W = ParamConst("Hello")
    with pytest.raises(TypeError, match=r"Cannot convert .* to an index"):
        s[W]


def test_ParamConst_overridable():
    x = ParamConst(1)
    assert x.overridable is False
    y = ParamConst(2, False)
    assert y.overridable is False
    z = x + y
    assert z.overridable is False
    u = -x
    assert u.overridable is False
    v = x.alias()
    assert v.overridable is False
    w = x + 1
    assert w.overridable is False

    x = ParamConst(1, "X", True)
    assert x.overridable is True
    y = ParamConst(2)
    assert y.overridable is False
    z = x + y
    assert z.overridable is True
    u = -x
    assert u.overridable is True
    v = x.alias()
    assert v.overridable is True
    w = x + 1
    assert w.overridable is True

    x = ParamConst(1, "X", True)
    assert x.overridable is True
    y = ParamConst(2, "Y", True)
    assert y.overridable is True
    z = x + y
    assert z.overridable is True
    u = -x
    assert u.overridable is True
    v = x.alias()
    assert v.overridable is True
    w = x + 1
    assert w.overridable is True


def test_ParamConst_S():
    # ParamConst with int
    x = ParamConst(42)
    assert x.S == 42
    assert isinstance(x.S, int)

    # ParamConst with unsigned Bits
    b = Bits(8, 0xFF)
    pc = ParamConst(b)
    assert isinstance(pc.S, SignedBits)
    assert pc.S.signed == -1
    assert pc.S.unsigned == 0xFF

    # ParamConst with smaller Bits
    c = Bits(4, 0xF)
    pc2 = ParamConst(c)
    assert isinstance(pc2.S, SignedBits)
    assert pc2.S.signed == -1
    assert pc2.S.unsigned == 0xF

    # ParamConst with positive Bits
    d = Bits(8, 0x7F)
    pc3 = ParamConst(d)
    assert pc3.S.signed == 127
    assert pc3.S.unsigned == 0x7F

    # ParamConst with unsupported type should raise TypeError
    pc4 = ParamConst("hello")
    with pytest.raises(TypeError, match=r"Cannot get signed view"):
        pc4.S


def test_ParamConst_arithmetic():
    # __pos__
    a = ParamConst(3)
    c = +a
    assert c is a

    # __neg__
    a = ParamConst(3)
    c = -a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == -3
    assert c.op == ParamConst.Op.NEG
    assert c.left is a
    assert c.right is None

    # __add__
    a = ParamConst(1)
    b = ParamConst(2)
    c = a + b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 3
    assert c.op == ParamConst.Op.ADD
    assert c.left is a
    assert c.right is b
    assert c.is_expr is True
    assert c.is_literal is False
    assert c.is_intermediate is True

    c = a + Bits(8, 2)
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 3
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.ADD
    assert c.left is a
    assert isinstance(c.right, Bits) and c.right == 2

    # __radd__
    c = 1 + a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 2
    assert c.op == ParamConst.Op.ADD
    assert isinstance(c.left, int) and c.left == 1
    assert c.right is a

    c = Bits(8, 1) + a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 2
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.ADD
    assert isinstance(c.left, Bits) and c.left == 1
    assert c.right is a

    # __sub__
    a = ParamConst(Bits(8, 8))
    b = ParamConst(Bits(8, 1))
    c = a - b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 7
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.SUB
    assert c.left is a
    assert c.right is b

    # __rsub__
    c = Bits(8, 16) - a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 8
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.SUB
    assert isinstance(c.left, Bits) and c.left == 16
    assert c.right is a

    # __mul__
    a = ParamConst(3)
    c = a * 4
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 12
    assert c.op == ParamConst.Op.MUL
    assert c.left is a
    assert isinstance(c.right, int) and c.right == 4

    # __rmul__
    c = Bits(8, 5) * a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 15
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.MUL
    assert isinstance(c.left, Bits) and c.left == 5
    assert c.right is a

    # __floordiv__
    a = ParamConst(63)
    b = ParamConst(7)
    c = a // b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 9
    assert c.op == ParamConst.Op.DIVU
    assert c.left is a
    assert c.right is b

    c = a // Bits(8, 7)
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 9
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.DIVU
    assert c.left is a
    assert isinstance(c.right, Bits) and c.right == 7

    with pytest.raises(ZeroDivisionError):
        a // ParamConst(0)
    with pytest.raises(ZeroDivisionError):
        a // 0
    with pytest.raises(ZeroDivisionError):
        a // Bits(8, 0)
    with pytest.raises(ValueError, match=r"Negative integer"):
        a // -1
    with pytest.raises(ValueError, match=r"Negative integer"):
        ParamConst(-1) // b
    with pytest.raises(ValueError, match=r"Signed Bits"):
        a // Bits(8, 7).S
    with pytest.raises(ValueError, match=r"Signed Bits"):
        ParamConst(Bits(8, 63).S) // b

    # __rfloordiv__
    c = 7 // b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 1
    assert c.op == ParamConst.Op.DIVU
    assert isinstance(c.left, int) and c.left == 7
    assert c.right is b

    c = Bits(8, 63) // b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 9
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.DIVU
    assert isinstance(c.left, Bits) and c.left == 63
    assert c.right is b

    with pytest.raises(ValueError, match=r"Negative integer"):
        -1 // b
    with pytest.raises(ValueError, match=r"Signed Bits"):
        Bits(8, 63).S // b

    # __mod__
    a = ParamConst(63)
    b = ParamConst(7)
    c = a % b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0
    assert c.op == ParamConst.Op.MODU
    assert c.left is a
    assert c.right is b

    c = a % Bits(8, 10)
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 3
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.MODU
    assert c.left is a
    assert isinstance(c.right, Bits) and c.right == 10

    with pytest.raises(ZeroDivisionError):
        a % ParamConst(0)
    with pytest.raises(ZeroDivisionError):
        a % 0
    with pytest.raises(ZeroDivisionError):
        a % Bits(8, 0)
    with pytest.raises(ValueError, match=r"Negative integer"):
        a % -1
    with pytest.raises(ValueError, match=r"Negative integer"):
        ParamConst(-1) % b
    with pytest.raises(ValueError, match=r"Signed Bits"):
        a % Bits(8, 7).S
    with pytest.raises(ValueError, match=r"Signed Bits"):
        ParamConst(Bits(8, 63).S) % b

    # __rmod__
    c = 100 % b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 2
    assert c.op == ParamConst.Op.MODU
    assert isinstance(c.left, int) and c.left == 100
    assert c.right is b

    c = Bits(8, 63) % b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 0
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.MODU
    assert isinstance(c.left, Bits) and c.left == 63
    assert c.right is b

    with pytest.raises(ValueError, match=r"Negative integer"):
        -1 % b
    with pytest.raises(ValueError, match=r"Signed Bits"):
        Bits(8, 63).S % b


def test_ParamConst_bitwise():
    # __and__
    a = ParamConst(0b1010)
    b = ParamConst(0b1100)
    c = a & b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b1000
    assert c.op == ParamConst.Op.AND
    assert c.left is a
    assert c.right is b
    assert c.is_expr is True
    assert c.is_literal is False
    assert c.is_intermediate is True

    c = a & Bits(8, 0b1111)
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 0b1010
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.AND
    assert c.left is a
    assert isinstance(c.right, Bits) and c.right == 0b1111

    # __rand__
    c = 0b0011 & a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b0010
    assert c.op == ParamConst.Op.AND
    assert isinstance(c.left, int) and c.left == 0b0011
    assert c.right is a

    c = Bits(8, 0b1001) & a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 0b1000
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.AND
    assert isinstance(c.left, Bits) and c.left == 0b1001
    assert c.right is a

    # __or__
    a = ParamConst(Bits(8, 0b10101100))
    b = ParamConst(Bits(8, 0b11001100))
    c = a | b
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 0b11101100
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.OR
    assert c.left is a
    assert c.right is b

    # __ror__
    c = Bits(8, 0b00110011) | a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 0b10111111
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.OR
    assert isinstance(c.left, Bits) and c.left == 0b00110011
    assert c.right is a

    # __xor__
    a = ParamConst(0b10101100)
    c = a ^ 0b11001100
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b01100000
    assert c.op == ParamConst.Op.XOR
    assert c.left is a
    assert isinstance(c.right, int) and c.right == 0b11001100

    # __rxor__
    c = Bits(8, 0b00110011) ^ a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 0b10011111
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.XOR
    assert isinstance(c.left, Bits) and c.left == 0b00110011
    assert c.right is a

    # __invert__
    a = ParamConst(Bits(8, 0b10101100))
    c = ~a
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 0b01010011
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.INV
    assert c.left is a
    assert c.right is None


def test_ParamConst_shift():
    # __lshift__
    a = ParamConst(0b00001111)
    c = a << 2
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b00111100
    assert c.op == ParamConst.Op.SHL
    assert c.left is a
    assert isinstance(c.right, int) and c.right == 2

    # __rlshift__
    shift_amount = ParamConst(2)
    c = 0b00001111 << shift_amount
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b00111100
    assert c.op == ParamConst.Op.SHL
    assert isinstance(c.left, int) and c.left == 0b00001111
    assert c.right is shift_amount

    c = Bits(8, 0b11110000) << shift_amount
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 0b11000000
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.SHL
    assert isinstance(c.left, Bits) and c.left == 0b11110000
    assert c.right is shift_amount

    # __rshift__
    a = ParamConst(Bits(8, 0b11110000))
    c = a >> Bits(3, 3)
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b00011110
    assert c.op == ParamConst.Op.SHRU
    assert c.left is a
    assert isinstance(c.right, Bits) and c.right == 3

    # __rrshift__
    shift_amount = ParamConst(Bits(3, 3))
    c = Bits(8, 0b11110000) >> shift_amount
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert isinstance(c.param_value, Bits)
    assert c.param_value == 0b00011110
    assert c.param_value.nbits == 8
    assert c.op == ParamConst.Op.SHRU
    assert isinstance(c.left, Bits) and c.left == 0b11110000
    assert c.right is shift_amount

    # SHRU: __rshift__ when self.param_value is non-negative int
    a = ParamConst(0b11110000)  # positive int → logical shift
    c = a >> 3
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b00011110
    assert c.op == ParamConst.Op.SHRU
    assert c.left is a
    assert isinstance(c.right, int) and c.right == 3

    # SHRU: __rrshift__ when left operand is non-negative int
    shift_amount = ParamConst(3)
    c = 0b11110000 >> shift_amount
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b00011110
    assert c.op == ParamConst.Op.SHRU
    assert isinstance(c.left, int) and c.left == 0b11110000
    assert c.right is shift_amount

    # SHRS: __rshift__ when self.param_value is negative int (arithmetic shift)
    a = ParamConst(-16)
    c = a >> 3
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == -2  # -16 >> 3 = -2 (arithmetic)
    assert c.op == ParamConst.Op.SHRS
    assert c.left is a
    assert isinstance(c.right, int) and c.right == 3

    # SHRS: __rshift__ when self is overridable
    X = ModuleParam(16, "X")  # default 16 (positive), but overridable
    c = X >> 2
    assert isinstance(c, ParamConst)
    assert c.param_value == 4
    assert c.op == ParamConst.Op.SHRS  # must be SHRS: X may become negative

    # SHRS: __rshift__ when self.param_value is signed Bits
    a = ParamConst(Bits(8, 0b11110000).S)
    c = a >> 3
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b11111110
    assert c.op == ParamConst.Op.SHRS
    assert c.left is a
    assert isinstance(c.right, int) and c.right == 3

    # SHRS: __rrshift__ when left operand is int
    shift_amount = ParamConst(3)
    c = -16 >> shift_amount
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == -2  # -16 >> 3 = -2 (arithmetic)
    assert c.op == ParamConst.Op.SHRS
    assert isinstance(c.left, int) and c.left == -16
    assert c.right is shift_amount

    # SHRS: __rrshift__ when left operand is signed Bits
    shift_amount = ParamConst(3)
    signed_val = Bits(8, 0b11110000).S
    c = signed_val >> shift_amount
    assert isinstance(c, ParamConst)
    assert c.param_name == ""
    assert c.param_value == 0b11111110
    assert c.op == ParamConst.Op.SHRS
    assert isinstance(c.left, SignedBits) and c.left == signed_val
    assert c.right is shift_amount


def test_ParamConst_comparison():
    # ParamConst ==, != ParamConst
    pc1 = ParamConst(42)
    pc2 = ParamConst(42)
    pc3 = ParamConst(100)
    assert type(pc1 == pc2) is bool
    assert pc1 == pc2
    assert not (pc1 != pc2)
    assert pc1 != pc3
    assert not (pc1 == pc3)

    # ParamConst ==, != int
    pc1 = ParamConst(50)
    assert type(pc1 != 50) is bool
    assert pc1 == 50
    assert not (pc1 != 50)
    assert pc1 != 100
    assert not (pc1 == 100)
    assert type(50 == pc1) is bool
    assert 50 == pc1
    assert not (50 != pc1)
    pc2 = ParamConst(Bits(8, 50))
    assert type(pc2 == 50) is Bits1
    assert pc2 == 50
    assert not (pc2 != 50)

    # ParamConst ==, != Bits
    pc1 = ParamConst(75)
    b = Bits(8, 75)
    assert type(pc1 == b) is Bits1
    assert pc1 == b
    assert not (pc1 != b)
    pc2 = ParamConst(Bits(8, 100))
    assert type(pc2 != b) is Bits1
    assert not (pc2 == b)
    assert pc2 != b

    # ParamConst(Bits) ==, != ParamConst(int)
    pc_bits = ParamConst(Bits(8, 200))
    pc_int = ParamConst(200)
    assert type(pc_bits == pc_int) is Bits1
    assert pc_bits == pc_int
    assert not (pc_bits != pc_int)
    assert pc_int == pc_bits
    assert not (pc_int != pc_bits)

    with pytest.raises(BitsWidthError, match=r"mismatch .* comparison"):
        ParamConst(Bits(16, 255)) == ParamConst(Bits(8, 255))
    with pytest.raises(ValueError, match=r"is too wide .* valid range:"):
        ParamConst(0x100) != ParamConst(Bits(8, 0))

    # ParamConst <, <=, >, >= ParamConst
    pc1 = ParamConst(50)
    pc2 = ParamConst(100)
    assert type(pc1 < pc2) is bool
    assert pc1 < pc2
    assert not (pc1 > pc2)
    assert pc1 <= pc2
    assert not (pc1 >= pc2)
    assert pc2 > pc1
    assert not (pc2 < pc1)
    assert pc2 >= pc1
    assert not (pc2 <= pc1)

    # ParamConst <, <=, >, >= int
    pc = ParamConst(50)
    assert type(pc < 100) is bool
    assert pc < 100
    assert not (pc > 100)
    assert pc <= 100
    assert not (pc >= 100)
    assert 100 > pc
    assert not (100 < pc)
    pc2 = ParamConst(Bits(8, 50))
    assert type(pc2 < 100) is Bits1
    assert pc2 < 100
    assert pc2 <= 100
    assert not (pc2 > 100)
    assert not (pc2 >= 100)

    # ParamConst <, <=, >, >= Bits
    pc = ParamConst(80)
    b = Bits(8, 100)
    assert type(pc < b) is Bits1
    assert pc < b
    assert pc <= b
    assert not (pc > b)
    assert not (pc >= b)
    pc2 = ParamConst(Bits(8, 200))
    assert type(pc2 > b) is Bits1
    assert pc2 > b
    assert pc2 >= b
    assert not (pc2 < b)
    assert not (pc2 <= b)

    # ParamConst(Bits) <, <=, >, >= ParamConst(int)
    pc_bits = ParamConst(Bits(8, 60))
    pc_int = ParamConst(90)
    assert type(pc_bits < pc_int) is Bits1
    assert pc_bits < pc_int
    assert pc_bits <= pc_int
    assert not (pc_bits > pc_int)
    assert not (pc_bits >= pc_int)


def test_ParamConst_assign():
    # Bits /= ParamConst
    x = Bits(8, 0, mutable=True)
    W = ParamConst(3)
    x /= W
    assert x == 3
    x /= Bits(8, 4) - W
    assert x == 1

    # Bits <<= ParamConst
    x = Bits(8, 0, mutable=True)
    W = ParamConst(Bits(8, 13))
    x <<= W
    assert x == 0
    assert x._next == 13
    x.flip()
    assert x == 13
    x <<= W + 7
    assert x == 13
    x.flip()
    assert x == 20

    # Signal /= ParamConst
    W = ParamConst(3)
    s = Signal(8)
    _fake_in_sim(s)
    s /= W
    assert s == 3
    s /= Bits(8, 4) + W
    assert s == 7

    # Signal <<= ParamConst
    s = Signal(8)
    _fake_in_sim(s)
    W = ParamConst(Bits(8, 0xAB))
    s <<= W
    assert s == 0
    s.flip()
    assert s == 0xAB
    s <<= W + 1
    assert s == 0xAB
    s.flip()
    assert s == 0xAC

    # Signal[] /= ParamConst
    s = Signal(8)
    _fake_in_sim(s)
    W = ParamConst(7)
    s[:4] /= W
    assert s == 7
    s[4:] /= Bits(4, 1) + W
    assert s == 0x87

    # Signal[] <<= ParamConst
    s = Signal(8)
    _fake_in_sim(s)
    W = ParamConst(Bits(4, 7))
    s[:4] <<= W
    assert s == 0
    s.flip()
    assert s == 7
    s[4:] <<= W + 1
    assert s == 7
    s.flip()
    assert s == 0x87


def test_ParamConst_inplace_assign():
    x = ParamConst(3)
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x += 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x -= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x *= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x @= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x /= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x //= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x %= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x **= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x &= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x |= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x ^= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x <<= 1
    with pytest.raises(TypeError, match=r"Cannot assign to a ParamConst"):
        x >>= 1


def test_ParamConst_iter():
    x = ParamConst(1)
    y = ParamConst(2)
    z = ParamConst(3)
    w = x + (y + 1) * (z - x)

    # Pre-order traversal: current → left → right
    # Tree structure:
    #        w(+)
    #       /    \
    #      x      mul(*)
    #            /    \
    #         add(+)  sub(-)
    #         /   \   /  \
    #        y    1  z    x
    nodes = list(iter(w))
    assert len(nodes) == 9

    assert nodes[0] is w
    assert nodes[0].op == ParamConst.Op.ADD
    assert nodes[1] is x
    mul_node = nodes[2]
    assert isinstance(mul_node, ParamConst)
    assert mul_node.op == ParamConst.Op.MUL
    add_node = nodes[3]
    assert isinstance(add_node, ParamConst)
    assert add_node.op == ParamConst.Op.ADD
    assert nodes[4] is y
    assert nodes[5] == 1
    sub_node = nodes[6]
    assert isinstance(sub_node, ParamConst)
    assert sub_node.op == ParamConst.Op.SUB
    assert nodes[7] is z
    assert nodes[8] is x

    # Test that iteration is independent (no shared state)
    it1 = iter(w)
    it2 = iter(w)
    assert it1 is not it2
    nodes1 = list(it1)
    nodes2 = list(it2)
    assert len(nodes1) == len(nodes2) == 9
    assert all(n1 is n2 for n1, n2 in zip(nodes1, nodes2))


def test_ParamConst_all_leaf_nodes_of():
    LP1 = LocalParam(8)
    LP1.param_name = "LP1"
    LP2 = LocalParam(16)
    LP2.param_name = "LP2"
    LP3 = LocalParam(Bits(8, 0xFF))
    LP3.param_name = "LP3"
    LP4 = LocalParam(Bits(8, 0))
    LP4.param_name = "LP4"
    MP1 = ModuleParam(8, "WIDTH")
    MP2 = ModuleParam(4, "HALF")
    MP3 = ModuleParam(2, "SHIFT")

    # Expression with LocalParam leaf nodes and int literal
    expr = LP1 * 2
    assert expr.all_leaf_nodes_of((int, LocalParam)) is True
    assert expr.all_leaf_nodes_of((LocalParam,)) is False
    assert expr.all_leaf_nodes_of((int,)) is False

    # Expression with only LocalParam leaf nodes
    expr = LP1 + LP2
    assert expr.all_leaf_nodes_of((LocalParam,)) is True
    assert expr.all_leaf_nodes_of((int,)) is False
    assert expr.all_leaf_nodes_of((int, LocalParam)) is True

    # Expression with Bits-valued LocalParam leaf nodes
    expr = LP3 - LP4
    assert expr.all_leaf_nodes_of((LocalParam,)) is True
    assert expr.all_leaf_nodes_of((int, LocalParam)) is True

    # Expression with ModuleParam leaf nodes
    expr = MP1 + MP2
    assert expr.all_leaf_nodes_of((ModuleParam,)) is True
    assert expr.all_leaf_nodes_of((int, ModuleParam)) is True
    assert expr.all_leaf_nodes_of((int,)) is False

    # Expression with int literal + ModuleParam leaf nodes
    expr = MP1 + 4
    assert expr.all_leaf_nodes_of((int, ModuleParam)) is True
    assert expr.all_leaf_nodes_of((ModuleParam,)) is False
    assert expr.all_leaf_nodes_of((int,)) is False

    # Expression with Bits literal + ModuleParam leaf nodes
    expr = MP1 + Bits(8, 4)
    assert expr.all_leaf_nodes_of((Bits, ModuleParam)) is True
    assert expr.all_leaf_nodes_of((ModuleParam,)) is False
    assert expr.all_leaf_nodes_of((Bits,)) is False

    # Intermediate nodes are skipped; leaf nodes: MP1, MP2, int 1, MP3, MP1
    expr = MP1 + (MP2 + 1) * (MP3 - MP1)
    assert expr.all_leaf_nodes_of((int, ModuleParam)) is True
    assert expr.all_leaf_nodes_of((ModuleParam,)) is False

    # Parameterized-width Bits in expression → rejected
    b_param = Bits(LP1, 1)
    expr = MP1 + b_param
    assert expr.all_leaf_nodes_of((int, Bits, ModuleParam)) is False

    # Unnamed LocalParam in expression → rejected
    LP_unnamed = LocalParam(8)
    expr = LP_unnamed + 1
    assert expr.all_leaf_nodes_of((int, LocalParam)) is False

    # Invalid argument: non-type objects should raise AssertionError
    expr = LP1 + LP2
    with pytest.raises(AssertionError):
        expr.all_leaf_nodes_of((int, "not a type"))
    with pytest.raises(AssertionError):
        expr.all_leaf_nodes_of((42,))


def test_ParamConst_all_overridable_leaves():
    x = ParamConst(1, "X")
    y = ParamConst(2, "Y")
    z = ParamConst(3, "Z")
    w = x + (y + 1) * (z - x)

    # By default, no parameters are overridable
    leaves = w.all_overridable_leaves()
    assert isinstance(leaves, set)
    assert len(leaves) == 0

    # Mark x as overridable
    x._overridable = True
    leaves = w.all_overridable_leaves()
    assert len(leaves) == 1
    assert "X" in leaves

    # Mark y as overridable
    y._overridable = True
    leaves = w.all_overridable_leaves()
    assert len(leaves) == 2
    assert "X" in leaves
    assert "Y" in leaves

    # Mark z as overridable
    z._overridable = True
    leaves = w.all_overridable_leaves()
    assert len(leaves) == 3
    assert "X" in leaves
    assert "Y" in leaves
    assert "Z" in leaves

    # All returned names correspond to overridable leaf parameters
    assert leaves == {"X", "Y", "Z"}

    # Test with w as intermediate expression
    v = w + 5
    leaves = v.all_overridable_leaves()
    assert len(leaves) == 3
    assert "X" in leaves
    assert "Y" in leaves
    assert "Z" in leaves

    # w and v are not in the result (no names)
    assert "w" not in leaves
    assert "v" not in leaves


def test_ParamConst_evaluate_with():
    # Initial value
    x = ParamConst(1, "X")
    y = ParamConst(2, "Y")
    z = ParamConst(3, "Z")
    w = x + (y + 1) * (z - x)
    assert isinstance(w.param_value, int)
    assert w.param_value == 7

    # Only x is overridable
    x = ParamConst(1, "X", True)
    y = ParamConst(2, "Y")
    z = ParamConst(3, "Z")
    w = x + (y + 1) * (z - x)
    assert isinstance(w.param_value, int)
    assert w.param_value == 7
    new = w.evaluate_with({"X": 2})
    # New value: 2 + (2 + 1) * (3 - 2) = 2 + 3 * 1 = 5
    assert isinstance(new, int)
    assert new == 5

    # Only y is overridable
    x = ParamConst(Bits(8, 1), "X")
    y = ParamConst(Bits(8, 2), "Y", True)
    z = ParamConst(Bits(8, 3), "Z")
    w = x + (y + 1) * (z - x)
    assert isinstance(w.param_value, Bits)
    assert w.param_value == 7
    new = w.evaluate_with({"Y": Bits(8, 4)})
    # New value: 1 + (4 + 1) * (3 - 1) = 1 + 5 * 2 = 11
    assert isinstance(new, Bits)
    assert new == 11

    # Only z is overridable
    x = ParamConst(Bits(8, 1), "X")
    y = ParamConst(2, "Y")
    z = ParamConst(3, "Z", True)
    w = x + (y + 1) * (z - x)
    assert isinstance(w.param_value, Bits)
    assert w.param_value == 7
    new = w.evaluate_with({"Z": 5})
    # New value: 1 + (2 + 1) * (5 - 1) = 1 + 3 * 4 = 13
    assert isinstance(new, Bits)
    assert new == 13

    # All parameters are overridable
    x = ParamConst(1, "X", True)
    y = ParamConst(2, "Y", True)
    z = ParamConst(3, "Z", True)
    w = x + (y + 1) * (z - x)
    assert isinstance(w.param_value, int)
    assert w.param_value == 7
    new = w.evaluate_with({"X": 2, "Y": 3, "Z": 6})
    # New value: 2 + (3 + 1) * (6 - 2) = 2 + 4 * 4 = 18
    assert isinstance(new, int)
    assert new == 18

    # Mix of overridable and non-overridable
    x = ParamConst(1, "X", True)
    y = ParamConst(2, "Y")
    z = ParamConst(Bits(8, 3), "Z", True)
    w = x + (y + 1) * (z - x)
    assert isinstance(w.param_value, Bits)
    assert w.param_value == 7
    new = w.evaluate_with({"X": 1, "Z": Bits(8, 10)})
    # New value: 1 + (2 + 1) * (10 - 1) = 1 + 3 * 9 = 28
    assert isinstance(new, Bits)
    assert new == 28


def test_ParamConst_replace_operand():
    a = ParamConst(1)
    b = ParamConst(2)
    c = a + b
    d = c * 2
    x = a * (b + d) - c
    y = d.alias()

    # Replace child node
    new_a = ParamConst(1)
    assert c.left is a
    c.replace_operand(a, new_a)
    assert c.left is new_a
    c.replace_operand(new_a, a)
    assert c.left is a

    # Replace grandchild node
    new_b = ParamConst(2)
    assert c.right is b
    assert d.left is c
    d.replace_operand(b, new_b)
    assert d.left is c
    assert c.right is new_b
    d.replace_operand(new_b, b)
    assert c.right is b

    # Replace middle node
    new_c = ParamConst(3)
    assert d.left is c
    d.replace_operand(c, new_c)
    assert d.left is new_c
    d.replace_operand(new_c, c)

    # Replace multiple nodes
    assert x.left.left is a
    assert x.left.right.right is d
    assert x.right is c
    assert d.left is c
    assert c.left is a
    x.replace_operand(a, new_a)
    assert x.left.left is new_a
    assert x.left.right.right is d
    assert x.right is c
    assert d.left is c
    assert c.left is new_a
    x.replace_operand(new_a, a)

    # Replace alias
    new_d = ParamConst(d.param_value)
    assert y.left is d
    assert y.right is None
    y.replace_operand(d, new_d)
    assert y.left is new_d
    assert y.right is None
    assert d.left is c
    y.replace_operand(new_d, d)
    assert y.left is d
    y.replace_operand(c, new_c)
    assert y.left is d
    assert y.right is None
    assert d.left is new_c


def test_clog2():
    # clog2(1) == 0
    x = ParamConst(1)
    bits = clog2(x)
    assert isinstance(bits, ParamConst)
    assert bits.param_name == ""
    assert bits.param_value == 0
    assert bits.overridable is False
    assert bits.op == ParamConst.Op.CLOG2
    assert bits.left is x
    assert bits.right is None

    # clog2(2) == 1
    y = ParamConst(2, overridable=True)
    bits = clog2(y)
    assert isinstance(bits, ParamConst)
    assert bits.param_name == ""
    assert bits.param_value == 1
    assert bits.overridable is True
    assert bits.op == ParamConst.Op.CLOG2
    assert bits.left is y
    assert bits.right is None

    # More values
    assert clog2(ParamConst(3)).param_value == 2
    assert clog2(ParamConst(64)).param_value == 6
    assert clog2(ParamConst(65)).param_value == 7
    assert clog2(ParamConst(255)).param_value == 8

    with pytest.raises(TypeError, match=r"must be an integer parameter expr"):
        clog2(42)
    with pytest.raises(TypeError, match=r"must be an integer parameter expr"):
        clog2(ParamConst(Bits(8, 255)))
    with pytest.raises(ValueError, match=r"must be a positive integer param"):
        clog2(ParamConst(0))
    with pytest.raises(ValueError, match=r"must be a positive integer param"):
        clog2(ParamConst(-1))
