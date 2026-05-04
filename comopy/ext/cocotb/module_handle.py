# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
ComoPy module handle class exposed to cocotb.
"""

from typing import Any

import comopy.spyre as sr

from .comopy_sim_handle import ComopySimHandle
from .signal_handle import SignalHandle
from .type_consts import MODULE


class ModuleHandle(ComopySimHandle):
    """ComoPy module handle exposed to cocotb."""

    _sr_module: sr.RawModule

    def __init__(self, sr_module: sr.RawModule) -> None:
        assert isinstance(sr_module, sr.RawModule)
        self._sr_module = sr_module
        self._type = MODULE
        self._name = sr_module.name

    @property
    def sr_module(self) -> sr.RawModule:
        return self._sr_module

    def get_handle_by_name(
        self,
        name: str,
        discovery_method: Any = None,
    ) -> ComopySimHandle | None:
        assert isinstance(name, str) and name != ""
        obj = getattr(self._sr_module, name, None)
        if obj is None:
            return None
        if not isinstance(obj, sr.CircuitObject):
            return None

        if isinstance(obj, sr.Signal):
            return SignalHandle(obj)
        assert False, "NOT IMPLEMENTED"
