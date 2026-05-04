# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
SPYRE lowering to CIRCT IR
"""

from .generate_ir import GenerateIR
from .ir_stage import IRStage
from .patch_directive import (
    SegmentPatch,
    StatementPatch,
    parse_patch_directive,
)

__all__ = [
    # Pass group
    "GenerateIR",
    # Stage
    "IRStage",
    # Patch directives
    "StatementPatch",
    "SegmentPatch",
    "parse_patch_directive",
]
