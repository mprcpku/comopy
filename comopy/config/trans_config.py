# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Translator stage configuration.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TranslatorConfig:

    dest_dir: str = ""  # Default: <top_module_dir>/build/
    debug_patch: bool = False  # Whether to keep patch directives for debugging

    @staticmethod
    def debug() -> TranslatorConfig:
        return TranslatorConfig(debug_patch=True)
