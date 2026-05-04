# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Patch directives to guide post-processing of generated code.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Sequence


@dataclass
class StatementPatch:
    """Patch directive that modifies a single statement."""

    id: str  # Unique identifier (temp wire name) for this patch
    old: str  # Regular expression to match the code to be patched
    new: str  # Replacement text (may contain backreferences like \1, \2)
    reason: str = ""  # Brief explanation of why this patch is needed

    def render(self) -> str:
        """Render as a patch comment line."""
        data = {
            "id": self.id,
            "old": self.old,
            "new": self.new,
            "reason": self.reason,
        }
        json_str = json.dumps(data, separators=(",", ":"))
        return f"@patch-stmt {json_str}"

    @classmethod
    def spill_fold(cls, patch_id: str, reason: str = "") -> StatementPatch:
        """Create a patch that marks a spill wire to be folded back."""
        return cls(
            id=patch_id,
            old="",
            new="",
            reason=reason,
        )

    @classmethod
    def parse(cls, line: str) -> StatementPatch:
        """Parse from a patch comment line."""
        prefix = "@patch-stmt "
        json_str = line[len(prefix) :]
        data = json.loads(json_str)
        return cls(
            id=data["id"],
            old=data["old"],
            new=data["new"],
            reason=data.get("reason", ""),
        )


@dataclass
class SegmentPatch:
    """Patch directive that modifies multiple statements."""

    id: str  # Unique identifier for this patch
    reason: str = ""  # Brief explanation of why this patch is needed
    patches: list[tuple[str, str]] = field(default_factory=list)

    def render_begin(self) -> str:
        """Render the opening patch comment line."""
        data = {"id": self.id, "reason": self.reason}
        json_str = json.dumps(data, separators=(",", ":"))
        return f"@patch-seg-begin {json_str}"

    def render_end(self) -> str:
        """Render the closing patch comment line."""
        data = {"id": self.id, "reason": self.reason}
        json_str = json.dumps(data, separators=(",", ":"))
        return f"@patch-seg-end {json_str}"

    @classmethod
    def parse_begin(cls, line: str) -> SegmentPatch:
        """Parse from a @patch-seg-begin comment line."""
        prefix = "@patch-seg-begin "
        json_str = line[len(prefix) :]
        data = json.loads(json_str)
        return cls(
            id=data["id"],
            reason=data.get("reason", ""),
        )

    @classmethod
    def parse_end(cls, line: str) -> SegmentPatch:
        """Parse from a @patch-seg-end comment line."""
        prefix = "@patch-seg-end "
        json_str = line[len(prefix) :]
        data = json.loads(json_str)
        return cls(
            id=data["id"],
            reason=data.get("reason", ""),
        )

    def collect_substs(self, lines: Sequence[str]) -> None:
        """Collect all @patch-seg-subst directives from the input lines."""
        for line in lines:
            line = line.lstrip()
            if line.startswith("// "):
                line = line[3:]
            if line.startswith("@patch-seg-subst "):
                json_str = line[len("@patch-seg-subst ") :]
                data = json.loads(json_str)
                self.patches.append((data["old"], data["new"]))


def render_seg_subst(old: str, new: str) -> str:
    """Render a @patch-seg-subst directive as a comment line."""
    data = {"old": old, "new": new}
    json_str = json.dumps(data, separators=(",", ":"))
    return f"@patch-seg-subst {json_str}"


def parse_patch_directive(line: str) -> StatementPatch | SegmentPatch:
    """Parse a patch directive from a comment line by its prefix type."""
    line = line.lstrip()
    if line.startswith("// "):
        line = line[3:]
    if line.startswith("@patch-stmt"):
        return StatementPatch.parse(line)
    elif line.startswith("@patch-seg-begin"):
        return SegmentPatch.parse_begin(line)
    assert False, "UNIMPLEMENTED"
