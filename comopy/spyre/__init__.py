# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Structural PYthon Representation for Execution (SPYRE)

An executable Python layer for synthesizable hardware structural description.
"""

from .assemble_sr import AssembleSR
from .check_modules import CheckModules
from .circuit_node import (
    Behavior,
    CircuitNode,
    Connection,
    Dependency,
    ModuleInst,
    Sensitivity,
)
from .circuit_object import CircuitObject, IODirection
from .connectable import Connectable
from .enum_base import AUTO, EnumBase
from .io_struct import IOStruct
from .module import AsyncResetModule, ClockedModule, Module, SyncResetModule
from .packed_struct import PackedStruct
from .parameter import LocalParam, ModuleParam
from .raw_module import RawModule, build, check, comb, seq
from .signal import Input, Logic, Output, Signal, Wire
from .signal_array import SignalArray
from .signal_bundle import SignalBundle, cat, rep
from .signal_slice import SignalSlice
from .sr_stage import SRStage

__all__ = [
    # Circuit object & tree node
    "CircuitObject",
    "CircuitNode",
    "Behavior",
    "ModuleInst",
    "Connection",
    "Dependency",
    "Sensitivity",
    # Module & package
    "RawModule",
    "Module",
    "ClockedModule",
    "AsyncResetModule",
    "SyncResetModule",
    "LocalParam",
    "ModuleParam",
    "build",
    "check",
    "comb",
    "seq",
    # Signal
    "Connectable",
    "IODirection",
    "Signal",
    "Wire",
    "Logic",
    "Input",
    "Output",
    "EnumBase",
    "SignalArray",
    "SignalBundle",
    "SignalSlice",
    "IOStruct",
    "PackedStruct",
    # Constants
    "AUTO",
    # Functions
    "cat",
    "rep",
    # Stage
    "AssembleSR",
    "CheckModules",
    "SRStage",
]
