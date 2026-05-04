# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Common utilities: workflow pipeline, error classes, and source-level helpers
"""

from .errors import (
    BitsAssignError,
    BitsWidthError,
    SRAssemblyError,
    SRCheckError,
    SRSyntaxError,
)
from .func_code_info import CodePosition, FuncCodeInfo
from .str_match import match_lines
from .workflow import BasePass, BaseStage, JobPipeline, PassGroup

__all__ = [
    # Errors
    "BitsAssignError",
    "BitsWidthError",
    "SRAssemblyError",
    "SRCheckError",
    "SRSyntaxError",
    # Code information
    "CodePosition",
    "FuncCodeInfo",
    # Workflow
    "BasePass",
    "PassGroup",
    "BaseStage",
    "JobPipeline",
    # String matching
    "match_lines",
]
