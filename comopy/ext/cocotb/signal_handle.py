# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
ComoPy signal handle class exposed to cocotb.
"""

import comopy.spyre as sr

from .comopy_sim_handle import ComopySimHandle
from .type_consts import FALLING, LOGIC, LOGIC_ARRAY, RISING, VALUE_CHANGE


class SignalHandle(ComopySimHandle):
    """ComoPy signal handle exposed to cocotb."""

    _sr_signal: sr.Signal

    def __init__(self, sr_signal: sr.Signal) -> None:
        assert isinstance(sr_signal, sr.Signal)
        self._sr_signal = sr_signal
        self._type = LOGIC if sr_signal.nbits == 1 else LOGIC_ARRAY
        self._name = sr_signal.name

    # Metadata
    #
    def get_num_elems(self) -> int:
        return self._sr_signal.nbits

    # Value read
    #
    def get_signal_val_binstr(self) -> str:
        value = int(self._sr_signal)
        # Convert to binary string with leading zeros, MSB first.
        return format(value, f"0{self._sr_signal.nbits}b")

    def get_signal_val_long(self) -> int:
        value = int(self._sr_signal)
        return value

    # Value write
    #
    def set_signal_val_binstr(self, action: int, value: str) -> None:
        assert isinstance(value, str) and value != ""
        # binstr is a string of '0'/'1' chars, one per bit (MSB first).
        # ComoPy does not support X/Z/U/W/L/H states.
        if any(c not in "01" for c in value):
            raise ValueError(f"ComoPy does not support X/Z states: {value!r}")
        self._sr_signal /= int(value, 2)

    def set_signal_val_int(self, action: int, value: int) -> None:
        self._sr_signal /= value

    # State
    #
    def save(self) -> None:
        self._last_value = self.get_signal_val_binstr()

    def changed(self) -> bool:
        new_value = self.get_signal_val_binstr()
        return new_value != getattr(self, "_last_value", None)

    def is_edge(self, edge: int) -> bool:
        old = getattr(self, "_last_value", "x")
        new = self.get_signal_val_binstr()
        if old == new:
            return False

        rising = old in ("0", "x") and new == "1"
        falling = old in ("1", "x") and new == "0"
        if edge == RISING:
            return rising
        elif edge == FALLING:
            return falling
        elif edge == VALUE_CHANGE:
            return True
        return False
