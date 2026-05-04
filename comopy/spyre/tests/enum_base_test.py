# Tests for EnumBase
#

import pytest

from comopy.bits import b2
from comopy.bitvals import Bits
from comopy.spyre.enum_base import AUTO, EnumBase


def test_EnumBase_init_subclass():
    class State(EnumBase):
        IDLE = AUTO
        BUSY = AUTO
        DONE = AUTO

    state = State()
    assert isinstance(state, EnumBase)
    assert hasattr(State, "_TYPE_WIDTH")
    assert State._TYPE_WIDTH == 2
    assert state.nbits == 2
    assert not state.is_parameterized
    assert not state.is_typedef_logic
    assert state.is_enum
    assert isinstance(State.IDLE, Bits)
    assert State.IDLE.nbits == 2
    assert State.IDLE == 0
    assert isinstance(State.BUSY, Bits)
    assert State.BUSY.nbits == 2
    assert State.BUSY == 1
    assert isinstance(State.DONE, Bits)
    assert State.DONE.nbits == 2
    assert State.DONE == 2

    with pytest.raises(ValueError, match="must be AUTO or an integer"):

        class FloatEnum(EnumBase):
            INVALID = 1.0

    with pytest.raises(ValueError, match="must be AUTO or an integer"):

        class StringEnum(EnumBase):
            INVALID = "invalid"

    with pytest.raises(ValueError, match="must have at least one enum member"):

        class EmptyEnum(EnumBase):
            pass


def test_EnumBase_values():
    # All AUTO: values assigned 0, 1, 2, ...
    class StateAuto(EnumBase):
        IDLE = AUTO
        BUSY = AUTO
        DONE = AUTO

    assert StateAuto.enum_names() == ["IDLE", "BUSY", "DONE"]
    assert StateAuto.IDLE == 0
    assert StateAuto.BUSY == 1
    assert StateAuto.DONE == 2

    # All int, sequential
    class StateInt(EnumBase):
        IDLE = 0
        BUSY = 1
        DONE = 2

    assert StateInt.enum_names() == ["IDLE", "BUSY", "DONE"]
    assert StateInt.IDLE == 0
    assert StateInt.BUSY == 1
    assert StateInt.DONE == 2

    # All int, unordered
    class Priority(EnumBase):
        LOW = 2
        HIGH = 0
        MED = 1

    assert Priority.enum_names() == ["HIGH", "MED", "LOW"]
    assert Priority.HIGH == 0
    assert Priority.MED == 1
    assert Priority.LOW == 2

    # Mixed AUTO and int, sequential
    class Mixed(EnumBase):
        A = 0
        B = AUTO
        C = AUTO

    assert Mixed.enum_names() == ["A", "B", "C"]
    assert Mixed.A == 0
    assert Mixed.B == 1
    assert Mixed.C == 2

    # Mixed AUTO and int, unordered
    class MixedUnordered(EnumBase):
        A = AUTO
        B = 2
        C = AUTO
        D = 1

    assert MixedUnordered.enum_names() == ["A", "D", "B", "C"]
    assert MixedUnordered.A == 0
    assert MixedUnordered.D == 1
    assert MixedUnordered.B == 2
    assert MixedUnordered.C == 3

    # Values not starting from 0
    with pytest.raises(ValueError, match="must start from 0"):

        class ShiftedEnum(EnumBase):
            A = 1
            B = 2
            C = 3

    # Duplicate values
    with pytest.raises(ValueError, match="Duplicate enum value"):

        class DupEnum(EnumBase):
            A = 0
            B = 0

    # Non-consecutive values
    with pytest.raises(ValueError, match="Non-consecutive enum values"):

        class GapEnum(EnumBase):
            A = 0
            B = 2


def _fake_in_sim(enum: EnumBase):
    enum._assembled = True
    enum._simulating = True


def test_EnumBase_simulate():
    class State(EnumBase):
        IDLE = AUTO
        BUSY = AUTO
        DONE = AUTO

    state = State()
    _fake_in_sim(state)

    # Initial value and comparisons
    assert state == 0
    assert state == State.IDLE
    assert state != State.BUSY
    assert state != State.DONE

    # Assignment
    state /= State.BUSY
    assert state == 1
    assert state == State.BUSY
    state /= 2  # illegal in IR
    assert state == 2
    assert state == State.DONE
    state /= b2(0)  # illegal in IR  # type: ignore
    assert state == 0
    assert state == State.IDLE
