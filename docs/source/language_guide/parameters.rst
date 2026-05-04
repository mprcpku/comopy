..
   ComoPy: Co-modeling tools for hardware generation with Python

   Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
   SPDX-License-Identifier: MIT

   Author: Chun Yang

Parameters
##########


Module Parameter
*****************

Module parameters provide configurable values that customize module structure and behavior.
``ModuleParam`` represents a module parameter and corresponds to Verilog's ``parameter`` declaration in module definitions.
Unlike local parameters, ``ModuleParam`` can be overridden during module instantiation.


Declaration
===========

.. Note
    Inheritance is not yet supported for module parameters.

Override
========


Parameters for bit widths
=========================

.. [To be revised]
    Module parameters are often used to specify bit widths.
    Parameterized-width signals can only be assigned to or operated with signals whose widths are defined by the same parameter.
    Mismatched widths would cause the actual widths to no longer align when parameter values change.

    **No default values for parameterized-width parameters**

    Module parameters can also use parameterized widths.
    Module parameters with parameterized widths cannot have default values, because ComoPy does not support constants with parameterized widths.
    When a constant uses a parameterized width, different parameter values could cause data truncation, leading to unexpected errors.
    Therefore, parameterized-width module parameters **must** be assigned values during module instantiation.

    **Strict bit-width enforcement**

    ComoPy strictly checks signal bit-widths and does not support implicit type conversions.
    All operands in assignments must have identically the same parameterized type.
    This strict checking prevents subtle bugs that could arise from silently truncating or padding data when parameter values change.

    **Supported operations**
    The following operations are supported for parameterized-width signals:
    - Assignment: `s.out @= s.in1`
    - Arithmetic operations: `s.out @= s.in1 + s.in2`
    - Bitwise operations: `s.out @= s.in1 & s.in2`
    - Reduction operations: `s.out @= s.in1.reduce_or()`
    - Comparison operations: `s.out @= s.in1 == s.in2`
    - Unary operations: `s.out @= ~s.in1`
    - Conditional expressions: `s.out @= s.in1 if s.sel else s.in2`
    - Indexing and slicing: `s.out @= s.in1[3:0]` (support fix-width part only)

    Not supported operations include:
    - Concatenation: `s.out @= cat(s.in1, s.in2)` (not supported because it can change the width)
    - Replication: `s.out @= rep(s.in1, 4)` (not supported because it can change the width)
    - As index: parameterized-width signals cannot be used as indices for other signals, because their widths are not fixed and could lead to invalid indexing when parameter values change.

    **Parameterized-width constants**
    Only support 0/1/-1 constants with parameterized widths, which are commonly used for bit masking and conditional expressions.

    Other values may lead to data truncation when parameter values change, causing unexpected errors.


Parameter references
====================

..
    Target, Syntax, Instant value, Limits


Local Parameter
****************
