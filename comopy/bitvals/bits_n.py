# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Predefined Bits types and constants.

b<N>: Type for N-bit constants (e.g., b8(0xAB) corresponds to Verilog 8'hAB).
"""

from .bits import Bits, Bits1

# Boolean constants
FALSE = Bits1(0)
TRUE = Bits1(1)

# Part-select directions
ASC = Bits1(0)
DESC = Bits1(1)

# Bits subclasses for constants
# Only b1~b64 are predefined due to insufficient synthesis tool support
# for wider constants.
b1 = type(Bits(1))
b2 = type(Bits(2))
b3 = type(Bits(3))
b4 = type(Bits(4))
b5 = type(Bits(5))
b6 = type(Bits(6))
b7 = type(Bits(7))
b8 = type(Bits(8))
b9 = type(Bits(9))
b10 = type(Bits(10))
b11 = type(Bits(11))
b12 = type(Bits(12))
b13 = type(Bits(13))
b14 = type(Bits(14))
b15 = type(Bits(15))
b16 = type(Bits(16))
b17 = type(Bits(17))
b18 = type(Bits(18))
b19 = type(Bits(19))
b20 = type(Bits(20))
b21 = type(Bits(21))
b22 = type(Bits(22))
b23 = type(Bits(23))
b24 = type(Bits(24))
b25 = type(Bits(25))
b26 = type(Bits(26))
b27 = type(Bits(27))
b28 = type(Bits(28))
b29 = type(Bits(29))
b30 = type(Bits(30))
b31 = type(Bits(31))
b32 = type(Bits(32))
b33 = type(Bits(33))
b34 = type(Bits(34))
b35 = type(Bits(35))
b36 = type(Bits(36))
b37 = type(Bits(37))
b38 = type(Bits(38))
b39 = type(Bits(39))
b40 = type(Bits(40))
b41 = type(Bits(41))
b42 = type(Bits(42))
b43 = type(Bits(43))
b44 = type(Bits(44))
b45 = type(Bits(45))
b46 = type(Bits(46))
b47 = type(Bits(47))
b48 = type(Bits(48))
b49 = type(Bits(49))
b50 = type(Bits(50))
b51 = type(Bits(51))
b52 = type(Bits(52))
b53 = type(Bits(53))
b54 = type(Bits(54))
b55 = type(Bits(55))
b56 = type(Bits(56))
b57 = type(Bits(57))
b58 = type(Bits(58))
b59 = type(Bits(59))
b60 = type(Bits(60))
b61 = type(Bits(61))
b62 = type(Bits(62))
b63 = type(Bits(63))
b64 = type(Bits(64))
