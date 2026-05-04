# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
ComoPy: Co-modeling tools for hardware generation with Python
"""

__version__ = "0.7.0"

from .bits import *  # for explicit imports of b<N>
from .bits import ASC, DESC, FALSE, TRUE
from .bitvals import (
    Bool,
    clog2,
)
from .config import (
    ComopyContext,
    IRConfig,
    SimulatorConfig,
    TranslatorConfig,
    comopy_context,
    get_comopy_context,
    set_comopy_context,
)
from .ir import IRStage
from .simulator import BaseSimulator, SimulatorStage
from .spyre import (
    AUTO,
    AsyncResetModule,
    EnumBase,
    Input,
    IOStruct,
    LocalParam,
    Logic,
    Module,
    ModuleParam,
    Output,
    PackedStruct,
    RawModule,
    SRStage,
    build,
    cat,
    check,
    comb,
    rep,
    seq,
)
from .testcases import BaseTestCase
from .translator import TranslatorStage
from .utils import (
    BitsAssignError,
    BitsWidthError,
    JobPipeline,
    SRAssemblyError,
    SRCheckError,
    SRSyntaxError,
)
from .verilator import VerilatorStage

__all__ = [
    # Bits
    "TRUE",
    "FALSE",
    "ASC",
    "DESC",
    # SR: modules
    "RawModule",
    "Module",
    "AsyncResetModule",
    # SR: parameters
    "LocalParam",
    "ModuleParam",
    # SR: signals
    "Logic",
    "Input",
    "Output",
    "EnumBase",
    "AUTO",
    "PackedStruct",
    "IOStruct",
    # SR: method tags
    "build",
    "check",
    "comb",
    "seq",
    # SR: functions
    "clog2",
    "Bool",
    "cat",
    "rep",
    # Simulator
    "BaseSimulator",
    # Workflow
    "SRStage",
    "IRStage",
    "SimulatorStage",
    "TranslatorStage",
    "VerilatorStage",
    "JobPipeline",
    # Configuration
    "ComopyContext",
    "IRConfig",
    "SimulatorConfig",
    "TranslatorConfig",
    "comopy_context",
    "get_comopy_context",
    "set_comopy_context",
    # Testing
    "BaseTestCase",
    # Errors
    "BitsAssignError",
    "BitsWidthError",
    "SRAssemblyError",
    "SRCheckError",
    "SRSyntaxError",
]
