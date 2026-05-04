# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
SPYRE module classes with implicit signal support.
"""

from .raw_module import RawModule
from .signal import Wire


class ClockedModule(RawModule):
    """Base class for SPYRE modules providing an implicit clock."""

    clk: Wire  # support type check

    # Class attributes
    _auto_pos_edges = ("clk",)


class AsyncResetModule(ClockedModule):
    """Base class for SPYRE modules with implicit clock and async reset."""

    rst_n: Wire  # support type check

    # Class attributes
    _auto_neg_edges = ("rst_n",)


class SyncResetModule(ClockedModule):
    """Base class for SPYRE modules with implicit clock and sync reset."""

    rst_n: Wire  # support type check

    # Class attributes
    _auto_ports = ("rst_n",)


# Module is an alias for ClockedModule, covering the most common case
Module = ClockedModule
