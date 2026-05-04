# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""Base class for SPYRE enumerations."""

from comopy.bitvals import Bits

from .signal import Logic


class _EnumAuto:
    """Sentinel for auto-assigned enum member values."""

    # Prevents adding attributes, enforcing immutability.
    __slots__ = ()

    def __repr__(self) -> str:
        return "AUTO"


# Singleton sentinel for auto-assigned enum values
AUTO = _EnumAuto()


class EnumBase(Logic):
    """Base class for SPYRE enumerations.

    Enumeration members are declared as class attributes with AUTO or
    sequential integer values. The bit-width is automatically inferred
    from the number of members.

    Example:
        class State(EnumBase):
            IDLE = AUTO
            BUSY = AUTO
            DONE = AUTO
        # Generates: typedef enum bit [1:0] { IDLE, BUSY, DONE }
    """

    _sorted_members: list[str]  # Sorted member names by their assigned values

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()

        # Collect enum members and assign values.
        members = {}
        enum_value = 0
        for name, value in cls.__dict__.items():
            if name.startswith("_"):
                continue
            if value is not AUTO and not isinstance(value, int):
                raise ValueError(
                    f"Member '{name}' in {cls.__name__} must be "
                    "AUTO or an integer constant."
                )
            if isinstance(value, int):
                enum_value = value
            members[name] = enum_value
            enum_value += 1
        num = len(members)
        if num == 0:
            raise ValueError(
                f"{cls.__name__} must have at least one enum member."
            )

        # Sort members by their assigned values.
        cls._sorted_members = sorted(members, key=lambda k: members[k])

        # Check all enum values.
        cls.__check_enum_values(members)

        # Set the bit-width based on the number of members.
        nbits = (num - 1).bit_length()
        cls._TYPE_WIDTH = nbits

        # Create Bits values for each member.
        for name in cls._sorted_members:
            bits = Bits(nbits, members[name])
            setattr(cls, name, bits)

    @classmethod
    def __check_enum_values(cls, members: dict[str, int]) -> None:
        # Check that values start from 0.
        first_name = cls._sorted_members[0]
        first_value = members[first_name]
        if first_value != 0:
            raise ValueError(
                f"Enum values in {cls.__name__} must start from 0: "
                f"{first_name} ({first_value})"
            )

        # Check for duplicate or non-consecutive values.
        num = len(cls._sorted_members)
        for i in range(num - 1):
            curr_name = cls._sorted_members[i]
            next_name = cls._sorted_members[i + 1]
            curr_val = members[curr_name]
            next_val = members[next_name]
            if curr_val == next_val:
                raise ValueError(
                    f"Duplicate enum value {curr_val} in {cls.__name__}: "
                    f"{curr_name}, {next_name}"
                )
            if next_val != curr_val + 1:
                raise ValueError(
                    f"Non-consecutive enum values in {cls.__name__}: "
                    f"{curr_name} ({curr_val}), {next_name} ({next_val})"
                )

    @classmethod
    def enum_names(cls) -> list[str]:
        """List of enum member names sorted by their values."""
        return cls._sorted_members

    # Logic
    #
    @property
    def is_typedef_logic(self) -> bool:
        return False

    @property
    def is_enum(self) -> bool:
        return True
