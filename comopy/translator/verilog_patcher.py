# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Patch generated SystemVerilog code based on directives embedded in comments.
"""

from __future__ import annotations

import re
from typing import Sequence, cast

from comopy.config import get_comopy_context
from comopy.ir import (
    SegmentPatch,
    StatementPatch,
    parse_patch_directive,
)

# Compiled regular expressions
#
# Hexadecimal literal in a marked shift amount, e.g., ">>> {5'h1}", "<< {5'h2}"
_re_hex_shamt = re.compile(r"(>>>|<<|>>) \{\d+'h([0-9a-f_]+)\}", re.IGNORECASE)

# 32-bit hexadecimal literal in a subscript, e.g., [32'h10], [N + 32'h1 +: 1]
_re_hex_i32_index = re.compile(
    r"\[(.*?)32'h([0-9a-f_]+)(.*?)\]", re.IGNORECASE
)

# 32-bit hexadecimal literal in a for loop header, e.g., for (i = 32'h0; ...)
_re_hex_i32_loop = re.compile(
    r"(for \(logic \[31:0\] .*?)32'h([0-9a-fA-F_]+)(.*?\) begin)"
)

# 64-bit decimal literal in an array size, e.g., ... mem[0:SIZE - 64'd1];
_re_i64_array_size = re.compile(r"(\s+logic .*)\[0:(.*?) - 64'd1\];$")

# Addition of tag zero to force spilling an index expression, e.g. ...+ 5'h0 +:
_re_index_tag_zero = re.compile(r" \+ \d+'h0 ([-+]):", re.IGNORECASE)

# Temporary wire for a CIRCT spill, e.g., "wire  [31:0] _GEN...;"
# Width is optional (non-capturing group), left stripped.
_re_temp_wire = re.compile(r"^wire\s+(?:\[\d+:\d+\])?\s+(_GEN.*?) = (.*?);$")

# Temporary reg assignment for a CIRCT spill, e.g., "_GEN... = ...;"
# Left stripped.
_re_temp_reg_assign = re.compile(r"^(_GEN.*?) = (.*?);$")

# Temporary wire for a forced spill, e.g., "wire [31:0] __module_T1 = ...;"
# Width is optional (non-capturing group), left stripped.
_re_spill_wire = re.compile(
    r"^wire\s+(?:\[\d+:\d+\])?\s+(__\w+__T\d+) = (.*?);$"
)

# Patch ID
_re_patch_id = re.compile(r"__\w+__T\d+")


def _normalize_hex_literals(line: str) -> str:
    """Normalize hexadecimal literals to decimal (32'h10 -> 16)."""

    def normalize_shamt(match) -> str:
        op = match.group(1)
        hex_value = match.group(2)
        decimal = str(int(hex_value.replace("_", ""), 16))
        return f"{op} {decimal}"

    def normalize_index(match) -> str:
        before = match.group(1)
        hex_value = match.group(2)
        after = match.group(3)
        decimal = str(int(hex_value.replace("_", ""), 16))
        return f"[{before}{decimal}{after}]"

    def normalize_loop_header(match) -> str:
        before = match.group(1)
        hex_value = match.group(2)
        after = match.group(3)
        decimal = str(int(hex_value.replace("_", ""), 16))
        return f"{before}{decimal}{after}"

    while _re_hex_shamt.search(line):
        line = _re_hex_shamt.sub(normalize_shamt, line)
    while _re_hex_i32_index.search(line):
        line = _re_hex_i32_index.sub(normalize_index, line)
    while _re_hex_i32_loop.search(line):
        line = _re_hex_i32_loop.sub(normalize_loop_header, line)
    if _re_i64_array_size.search(line):
        line = _re_i64_array_size.sub(r"\1[0:\2 - 1];", line)
    return line


def _patch_line(old: str, new: str, line: str) -> tuple[str, int]:
    assert old != "" and new != ""
    patched, count = re.subn(old, new, line, count=1)
    if re.search(old, patched):
        raise RuntimeError(
            "Failed to patch Verilog: patch pattern matched multiple times.\n"
            f"  pattern    : {old}\n"
            f"  replacement: {new}\n"
            f"  source code: {line}"
        )
    return patched, count


class VerilogStatement:
    """A single statement that may span multiple code lines."""

    lines: list[str]

    def __init__(self, lines: Sequence[str]) -> None:
        self.lines = list(lines)

    @staticmethod
    def collect(lines: Sequence[str], lineno: int) -> VerilogStatement:
        """Collect lines until a statement ends."""
        stmt_lines = []
        stripped = ""
        while lineno < len(lines):
            line = lines[lineno]
            lineno += 1
            stmt_lines.append(line)
            stripped = line.strip()
            # Normally, a statement ends with ';'.
            if stripped.endswith(";"):
                break
            # Some statements may contain patches but do not end with ';'.
            if stripped.startswith("if"):
                break
            if stripped.startswith("unique case"):
                break
            if stripped.startswith("casez"):
                break

        assert stmt_lines
        return VerilogStatement(stmt_lines)

    def to_stripped_line(self) -> str:
        """Return a single line by joining all left stripped lines."""
        return " ".join(line.lstrip() for line in self.lines)

    def to_indented_line(self) -> str:
        """Return a single line by joining all lines, keeping the indent."""
        lines = [self.lines[0]] + [line.lstrip() for line in self.lines[1:]]
        return " ".join(lines)

    def patch(self, patch: StatementPatch, expr: str) -> VerilogStatement:
        """Apply a statement patch and a spilled expression."""
        patched_lines = []
        patched_count = 0
        for line in self.lines:
            if expr:
                # Replace spill wire name with the patched expression.
                normalized = _normalize_hex_literals(line)
                patched = normalized.replace(patch.id, expr, 1)
                assert patch.id not in patched
            else:
                # Remove additional zero for index expressions, if present.
                orig = _re_index_tag_zero.sub(r" \1:", line, count=1)
                # Normalize hexadecimal literals in the original line.
                normalized = _normalize_hex_literals(orig)
                # Patch the normalized line.
                if patch.old == "":
                    # Nothing to patch if the spill wire has been inlined.
                    patched = normalized
                else:
                    patched, count = _patch_line(
                        patch.old, patch.new, normalized
                    )
                    patched_count += count
            patched_lines.append(patched)

        # No patching.
        if expr or patch.old == "":
            return VerilogStatement(patched_lines)

        # Retry patching the joined line.
        if patched_count == 0:
            one_line = self.to_indented_line()
            orig = _re_index_tag_zero.sub(r" \1:", one_line, count=1)
            normalized = _normalize_hex_literals(orig)
            patched, patched_count = _patch_line(
                patch.old, patch.new, normalized
            )
            patched_lines = [patched]

        if patched_count == 0:
            raise RuntimeError(
                "Failed to patch Verilog: unable to match patch pattern.\n"
                f"  pattern    : {patch.old}\n"
                f"  replacement: {patch.new}\n"
                f"  source code: {''.join(self.lines)}"
            )
        if patched_count > 1:
            raise RuntimeError(
                "Failed to patch Verilog: patch pattern matched "
                "multiple times.\n"
                f"  pattern    : {patch.old}\n"
                f"  replacement: {patch.new}\n"
                f"  source code: {''.join(self.lines)}"
            )

        return VerilogStatement(patched_lines)


class VerilogSegment:
    """A block of statements bounded by @patch-seg-begin/end."""

    lines: list[str]

    def __init__(self, lines: Sequence[str]) -> None:
        self.lines = list(lines)

    @staticmethod
    def collect(code_lines: Sequence[str], lineno: int) -> VerilogSegment:
        """Collect lines from current position until @patch-seg-end."""
        seg_lines: list[str] = []

        while lineno < len(code_lines):
            line = code_lines[lineno]
            seg_lines.append(line)
            lineno += 1
            stripped = line.lstrip()
            assert not stripped.startswith("// @patch-seg-begin")
            if stripped.startswith("// @patch-seg-end"):
                break
        else:
            raise RuntimeError("Missing @patch-seg-end for patch segment.")

        return VerilogSegment(seg_lines)

    def patch(self, old: str, new: str) -> VerilogSegment:
        """Apply a simple string substitution patch to all lines."""
        if old == "":
            assert new == ""

        patched_lines = []
        patched_count = 0
        for line in self.lines:
            if line.lstrip().startswith("// @patch-seg"):
                continue

            # Normalize hexadecimal literals in the original line.
            normalized = _normalize_hex_literals(line)

            # Try to patch the normalized line.
            if old == "":
                patched = normalized
            else:
                patched, count = _patch_line(old, new, normalized)
                patched_count += count
            patched_lines.append(patched)

        if old != "" and patched_count == 0:
            source = "\n".join(self.lines)
            raise RuntimeError(
                "Failed to patch Verilog: unable to match patch pattern.\n"
                f"  pattern    : {old}\n"
                f"  replacement: {new}\n"
                f"  source code:\n{source}"
            )
        if patched_count > 1:
            source = "\n".join(self.lines)
            raise RuntimeError(
                "Failed to patch Verilog: patch pattern matched "
                "multiple times.\n"
                f"  pattern    : {old}\n"
                f"  replacement: {new}\n"
                f"  source code:\n{source}"
            )

        return VerilogSegment(patched_lines)


class VerilogPatcher:
    """Patcher for generated SystemVerilog based on embedded directives."""

    debug_patch: bool
    code_lines: list[str]
    lineno: int
    patched_lines: list[str]
    spilled_exprs: dict[str, str]  # Map wire names to spilled expressions

    def __init__(self, code: str) -> None:
        context = get_comopy_context()
        self.debug_patch = context.trans_config.debug_patch

        self.code_lines = code.split("\n")
        self.lineno = 0
        self.patched_lines = []
        self.spilled_exprs = {}

    def __call__(self) -> str:
        while self.lineno < len(self.code_lines):
            # Scan the next line.
            line = self.code_lines[self.lineno]
            stripped = line.lstrip()
            if stripped.startswith("//"):
                # Comment line without a patch directive
                if not stripped.startswith("// @patch"):
                    self.patched_lines.append(line)
                    self.lineno += 1
                    continue
            elif stripped.startswith("wire"):
                # Try to parse a spilled expression.
                stmt = VerilogStatement.collect(self.code_lines, self.lineno)
                self.lineno += len(stmt.lines)
                id = self.parse_spilled_expr(stmt.to_stripped_line())
                if id and not id.startswith("_GEN"):
                    if self.debug_patch:
                        if len(stmt.lines) == 1:
                            self.patched_lines.append(f"/* {line} */")
                        else:
                            self.patched_lines.append("/*")
                            self.patched_lines.extend(stmt.lines)
                            self.patched_lines.append(" */")
                else:
                    # Normalize hexadecimal literals in statement lines.
                    lines = [_normalize_hex_literals(L) for L in stmt.lines]
                    self.patched_lines.extend(lines)
                continue
            else:
                # Normalize hexadecimal literals in a code line.
                normalized = _normalize_hex_literals(line)
                self.patched_lines.append(normalized)
                self.lineno += 1
                continue

            # Collect patch directives.
            patches: list[StatementPatch | SegmentPatch] = []
            if stripped.startswith("// @patch-seg-begin"):
                if self.debug_patch:
                    self.patched_lines.append(line)
                patch = parse_patch_directive(stripped)
                assert isinstance(patch, SegmentPatch)
                patches.append(patch)
                self.lineno += 1
            else:
                while stripped.startswith("// @patch-stmt"):
                    if self.debug_patch:
                        self.patched_lines.append(line)
                    patch = parse_patch_directive(stripped)
                    assert isinstance(patch, StatementPatch)
                    patches.append(patch)
                    self.lineno += 1

                    assert self.lineno < len(self.code_lines)
                    line = self.code_lines[self.lineno]
                    stripped = line.lstrip()

            if isinstance(patches[0], StatementPatch):
                assert all(isinstance(p, StatementPatch) for p in patches)
                self.apply_statement_patches(
                    cast(list[StatementPatch], patches)
                )
            elif isinstance(patches[0], SegmentPatch):
                assert len(patches) == 1
                self.apply_segment_patch(patches[0])
            else:
                raise ValueError("Unknown patch directive type.")

        # Ensure the last line ends with a newline.
        last_line = self.patched_lines[-1]
        assert last_line == "endmodule"
        self.patched_lines[-1] = last_line + "\n"
        return "\n".join(self.patched_lines)

    def parse_spilled_expr(self, line: str) -> str:
        match = (
            _re_spill_wire.match(line)
            or _re_temp_wire.match(line)
            or _re_temp_reg_assign.match(line)
        )
        if not match:
            return ""
        id = match.group(1)
        expr = match.group(2)
        assert id not in self.spilled_exprs
        self.spilled_exprs[id] = expr
        return id

    def apply_statement_patches(
        self, patches: Sequence[StatementPatch]
    ) -> None:
        # Get the next statement. Parse its spilled expressions, if any.
        stmt = self.__next_statement()

        # Apply all patches to this statement.
        for patch in patches:
            expr = self.__patch_spilled_expr(patch)
            stmt = stmt.patch(patch, expr)
        self.patched_lines.extend(stmt.lines)

    def __next_statement(self) -> VerilogStatement:
        stmt = VerilogStatement.collect(self.code_lines, self.lineno)
        self.lineno += len(stmt.lines)
        if self.debug_patch:
            self.patched_lines.append("/*")
            self.patched_lines.extend(stmt.lines)

        # Parse spilled expressions, if any.
        temp_wire_lines = []
        id = self.parse_spilled_expr(stmt.to_stripped_line())
        while id:
            if id.startswith("_GEN"):
                # Normalize hexadecimal literals in statement lines.
                lines = [_normalize_hex_literals(L) for L in stmt.lines]
                temp_wire_lines.extend(lines)
            stmt = VerilogStatement.collect(self.code_lines, self.lineno)
            self.lineno += len(stmt.lines)
            if self.debug_patch:
                self.patched_lines.extend(stmt.lines)
            id = self.parse_spilled_expr(stmt.to_stripped_line())

        if self.debug_patch:
            self.patched_lines.append(" */")
        self.patched_lines.extend(temp_wire_lines)
        return stmt

    def __patch_spilled_expr(self, patch: StatementPatch) -> str:
        if patch.id not in self.spilled_exprs:
            # No spill wire
            return ""
        expr = self.spilled_exprs[patch.id]

        # Remove additional zero for forced spilling, if present.
        orig = _re_index_tag_zero.sub(r" \1:", expr, count=1)

        # Normalize hexadecimal literals in the spilled expression.
        normalized = _normalize_hex_literals(orig)

        # Patch the spilled expression.
        if patch.old == "":
            # Just replace this spill wire later.
            assert patch.new == ""
            patched = normalized
        else:
            patched, count = _patch_line(patch.old, patch.new, normalized)
            assert count == 1

        # Replace all patch IDs with their corresponding spilled expressions.
        while True:
            match = _re_patch_id.search(patched)
            if not match:
                break
            id = match.group(0)
            assert id in self.spilled_exprs
            expr = self.spilled_exprs[id]  # Patched expression
            patched = patched[: match.start()] + expr + patched[match.end() :]

        # Update the spilled expression with the patched version.
        self.spilled_exprs[patch.id] = patched
        return patched

    def apply_segment_patch(self, patch: SegmentPatch) -> None:
        # Get the code segment for this patch.
        segment = VerilogSegment.collect(self.code_lines, self.lineno)
        self.lineno += len(segment.lines)
        if self.debug_patch:
            # Do not show all original code.
            # There is dynamic value in parameter initialization
            # for parameterized widths (WIDTH'd8 -> ????'d8).
            self.patched_lines.append(segment.lines[-1])

        # Collect all substitutions.
        patch.collect_substs(segment.lines)

        if not patch.patches:
            # No substitutions, just append the original segment.
            segment = segment.patch("", "")
        else:
            # Apply all substitutions to this segment.
            for old, new in patch.patches:
                segment = segment.patch(old, new)
        self.patched_lines.extend(segment.lines)
