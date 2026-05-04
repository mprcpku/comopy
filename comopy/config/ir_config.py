# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
IR stage configuration.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class IRConfig:
    comment_instance: bool = False

    @staticmethod
    def debug() -> IRConfig:
        return IRConfig(
            comment_instance=True,
        )
