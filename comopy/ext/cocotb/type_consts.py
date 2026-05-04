# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Type constants used by the ComoPy simulator handles.

Mirror cocotb.simulator integer values exactly so that cocotb's handle.py
type-dispatch logic works unchanged.
"""

# Object-type constants (used by gpi_sim_hdl.get_type())
UNKNOWN: int = 0
MEMORY: int = 1
MODULE: int = 2
NETARRAY: int = 6
ENUM: int = 7
STRUCTURE: int = 8
REAL: int = 9
INTEGER: int = 10
STRING: int = 11
GENARRAY: int = 12
PACKAGE: int = 13
PACKED_STRUCTURE: int = 14
LOGIC: int = 15
LOGIC_ARRAY: int = 16

# Iterator-mode constants (used by gpi_sim_hdl.iterate())
OBJECTS: int = 1
DRIVERS: int = 2
LOADS: int = 3

# Edge constants (used by register_value_change_callback())
RISING: int = 0
FALLING: int = 1
VALUE_CHANGE: int = 2

# Range-direction constants (used by gpi_sim_hdl.get_range())
RANGE_NO_DIR: int = 0
RANGE_UP: int = 1
RANGE_DOWN: int = -1
