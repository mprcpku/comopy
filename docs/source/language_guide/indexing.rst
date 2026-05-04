..
   ComoPy: Co-modeling tools for hardware generation with Python

   Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
   SPDX-License-Identifier: MIT

   Author: Chun Yang

Bits Indexing
#############

..
    Three indexing modes are supported: bit selection, slicing, and part selection.
    Bit selection: a single position, returns b1, supports variable index.
    Slicing: a contiguous range, returns Bits, does not support variable index.
    Part selection: selects by width, returns Bits, supports variable index but not variable width.

Bit Selection
*************

..
    Integer expressions are folded. Use localparam to preserve the expression.


Slicing
*******


Part Selection
**************
