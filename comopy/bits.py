# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Predefined Bits types and constants.

- b<N>: Type for N-bit constants (e.g., b8(0xAB) corresponds to Verilog 8'hAB).
- TRUE, FALSE, ASC, DESC: Commonly used 1-bit constants.
"""

from .bitvals.bits_n import *
