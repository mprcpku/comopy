# Tests for PackedStruct
#

import pytest

from comopy.spyre.assemble_sr import AssembleSR
from comopy.spyre.circuit_object import CircuitObject, IODirection
from comopy.spyre.packed_struct import PackedStruct, StructView
from comopy.spyre.raw_module import RawModule, build
from comopy.spyre.signal import Input, Logic
from comopy.utils.errors import SRAssemblyError


def _fake_in_sim(obj: CircuitObject):
    obj._simulating = True


def test_StructView():
    class AddIn(PackedStruct):
        cin = Logic()
        a = Logic(8)
        b = Logic(8)

    # From integer: 0x1_AB_CD
    view1 = StructView(AddIn, 0x1_AB_CD)
    assert view1.cin == 1
    assert view1.a == 0xAB
    assert view1.b == 0xCD

    # int() conversion
    assert int(view1) == 0x1_AB_CD

    # Different value
    view2 = StructView(AddIn, 0x00_12_34)
    assert view2.cin == 0
    assert view2.a == 0x12
    assert view2.b == 0x34
    assert int(view2) == 0x00_12_34

    # Field width isolation
    view3 = StructView(AddIn, 0xFF_FF_FF)  # all bits set
    assert view3.cin == 1
    assert view3.a == 0xFF
    assert view3.b == 0xFF

    # Invalid field name raises AttributeError.
    with pytest.raises(AttributeError, match="'AddIn' has no field 'missing'"):
        view1.missing

    # From fields: all fields specified
    view4 = StructView(AddIn, cin=1, a=0xAB, b=0xCD)
    assert view4.cin == 1
    assert view4.a == 0xAB
    assert view4.b == 0xCD
    assert int(view4) == 0x1_AB_CD

    # From fields: partial fields (unspecified default to 0)
    view5 = StructView(AddIn, cin=1, a=0x12)
    assert view5.cin == 1
    assert view5.a == 0x12
    assert view5.b == 0x00

    # Mixing positional and kwargs raises TypeError.
    with pytest.raises(TypeError, match=r"\.view\(\) cannot mix positional"):
        StructView(AddIn, 0x1234, a=0xAB)

    # Invalid field name raises AttributeError.
    with pytest.raises(AttributeError, match="'AddIn' has no field 'missing'"):
        StructView(AddIn, missing=0xFF)


def test_PackedStruct_init():
    class Struct(PackedStruct):
        a = Logic(4)
        b = Logic(8)

    ps = Struct()
    assert ps.assembled is False
    assert ps.simulating is False
    assert ps.is_module is False
    assert ps.is_package is False
    assert ps.is_port is False
    assert ps.mutable is True
    assert ps.nbits == 12
    assert ps._fields == []

    with pytest.raises(AssertionError):
        ps.all_fields  # not assembled yet

    with pytest.raises(RuntimeError, match="is a simulation-time API"):
        ps /= 0


def test_PackedStruct_direction():
    class Struct(PackedStruct):
        a = Logic(4)
        b = Logic(8)

    ps = Struct()
    assert ps.direction is None
    assert ps.is_port is False
    assert ps.is_input_port is False
    assert ps.is_output_port is False
    assert ps.is_scalar_input is False

    port = ps.input()
    assert port is ps
    assert port.direction == IODirection.In
    assert port.is_port is True
    assert port.is_input_port is True
    assert port.is_output_port is False
    assert port.is_scalar_input is False
    with pytest.raises(RuntimeError, match=r"Cannot change .* direction"):
        ps.output()

    ps = Struct().output()
    assert ps.direction == IODirection.Out
    assert ps.is_port is True
    assert ps.is_input_port is False
    assert ps.is_output_port is True
    with pytest.raises(RuntimeError, match=r"Cannot change .* direction"):
        ps.input()


def test_PackedStruct_assemble():
    class Struct(PackedStruct):
        a = Logic(4)
        b = Logic(8)

    class Top(RawModule):
        @build
        def build(s):
            s.ps = Struct()

    top = Top()
    AssembleSR()(top)
    assert top.ps.assembled
    assert top.ps.nbits == 12
    assert top.ps.a is not Struct.a
    assert top.ps.b is not Struct.b
    assert isinstance(top.ps.a, Logic)
    assert top.ps.a.assembled
    assert top.ps.a.nbits == 4
    assert isinstance(top.ps.b, Logic)
    assert top.ps.b.assembled
    assert top.ps.b.nbits == 8
    all_fields = top.ps.all_fields
    assert len(all_fields) == 2
    assert all_fields[0] is top.ps.a
    assert all_fields[1] is top.ps.b


def test_PackedStruct_assign():
    class Struct(PackedStruct):
        a = Logic(4)
        b = Logic(8)
        c = Logic(4)

    class Top(RawModule):
        @build
        def build(s):
            s.ps = Struct()

    top = Top()
    AssembleSR()(top)
    assert top.ps.assembled
    assert top.ps.nbits == 16
    assert top.ps.all_fields
    assert top.ps.all_fields[0] is top.ps.a
    assert top.ps.all_fields[1] is top.ps.b
    assert top.ps.all_fields[2] is top.ps.c

    with pytest.raises(RuntimeError, match="is a simulation-time API"):
        top.ps /= 0

    _fake_in_sim(top.ps)
    _fake_in_sim(top.ps.a)
    _fake_in_sim(top.ps.b)
    _fake_in_sim(top.ps.c)

    # packed assignment
    top.ps.a /= 0b0011
    top.ps.b /= 0b0000_1111
    top.ps.c /= 0b1100
    assert top.ps == 0b0011_0000_1111_1100
    top.ps /= 0b1010_1100_0101_0011
    assert top.ps == 0b1010_1100_0101_0011
    assert top.ps.a == 0b1010
    assert top.ps.b == 0b1100_0101
    assert top.ps.c == 0b0011
    top.ps.b /= -1

    # slice
    assert top.ps[:8] == 0b1111_0011
    top.ps[8:] /= top.ps[:8]
    assert top.ps.a == 0b1111
    assert top.ps.b == 0b0011_1111
    assert top.ps.c == 0b0011


def test_PackedStruct_nested():
    class Inner(PackedStruct):
        a = Logic(4)
        b = Logic(8)

    class Outer(PackedStruct):
        inner = Inner()
        c = Logic(4)

    class Top(RawModule):
        @build
        def build(s):
            s.ps = Outer()

    top = Top()
    AssembleSR()(top)
    assert top.ps.assembled
    assert top.ps.nbits == 16
    assert top.ps.all_fields
    assert top.ps.all_fields[0] is top.ps.inner
    assert top.ps.all_fields[1] is top.ps.c
    assert top.ps.inner.assembled
    assert top.ps.inner.nbits == 12
    assert top.ps.inner.all_fields
    assert top.ps.inner.all_fields[0] is top.ps.inner.a
    assert top.ps.inner.all_fields[1] is top.ps.inner.b


def _check_error(top: RawModule, error: str):
    with pytest.raises(SRAssemblyError, match=error):
        AssembleSR()(top)


def test_PackedStruct_errors():
    # Conflicting part name
    class StructConflict(RawModule):
        class Struct(PackedStruct):
            input = Logic(32)
            en = Logic()

        @build
        def build_all(s):
            s.ss = s.Struct()

    _check_error(StructConflict(), r"Cannot overwrite attribute 'input'")

    # Directed signal
    class StructInput(RawModule):
        class Struct(PackedStruct):
            info = "Not a signal"
            in_ = Input()
            out = Logic()

        @build
        def build_all(s):
            s.ss = s.Struct()

    _check_error(StructInput(), r"Directed signal 'in_' in packed struct")

    # Empty structure
    class StructEmpty(RawModule):
        class Struct(PackedStruct):
            info = "Not a signal"

        @build
        def build_all(s):
            s.ss = s.Struct()

    _check_error(StructEmpty(), r"Empty packed structure 'Struct'")


# Print all error messages by replacing _check_error
#
def _print_assembly_error(top: RawModule, error: str):
    try:
        AssembleSR()(top)
    except SRAssemblyError as e:
        print(e)


def print_PackedStruct_errors():
    global _check_error
    orig_check_error = _check_error
    _check_error = _print_assembly_error
    test_PackedStruct_errors()
    _check_error = orig_check_error
