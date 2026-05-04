# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang


"""
SR stage: Assembles all SPYRE objects.
"""

from typing import Any

from comopy.utils import BaseStage, PassGroup

from .assemble_sr import AssembleSR
from .check_modules import CheckModules
from .package import Package
from .raw_module import RawModule


class SRStage(BaseStage):
    def __init__(self) -> None:
        group = PassGroup(AssembleSR(), CheckModules())
        super().__init__(group)

    def check_input(self, input: Any) -> None:
        if not isinstance(input, (RawModule, Package)):
            raise TypeError(f"{self.name} expects a SPYRE module or package.")
