# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
IR stage: Transforms an assembled SPYRE circuit tree into CIRCT IR.
"""

from typing import Any

from comopy.spyre import CircuitNode
from comopy.utils import BaseStage

from .generate_ir import GenerateIR


class IRStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(GenerateIR())

    def check_input(self, input: Any) -> None:
        stage = self.name
        if not isinstance(input, CircuitNode):
            raise TypeError(
                f"{stage}: input must be a SPYRE CircuitNode "
                "(the root of a circuit tree)."
            )
        if not input.is_root:
            raise ValueError(
                f"{stage}: input must be the root of a circuit tree."
            )
