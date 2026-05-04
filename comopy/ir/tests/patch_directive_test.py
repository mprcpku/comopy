# Tests for patch directives
#

from comopy.ir.patch_directive import (
    SegmentPatch,
    StatementPatch,
    parse_patch_directive,
)


def test_StatementPatch():
    patch = StatementPatch(
        id="ID", old=r"foo\((\w+)\)", new=r"bar(\1)", reason="Reason"
    )
    line = patch.render()
    assert line.startswith("@patch-stmt ")
    parsed_patch = StatementPatch.parse(line)
    assert parsed_patch == patch


def test_SegmentPatch():
    patch = SegmentPatch(id="SEG_ID", reason="Reason")
    begin_line = patch.render_begin()
    end_line = patch.render_end()
    assert begin_line.startswith("@patch-seg-begin ")
    assert end_line.startswith("@patch-seg-end ")

    parsed_patch = SegmentPatch.parse_begin(begin_line)
    assert parsed_patch.id == patch.id
    assert parsed_patch.reason == patch.reason

    parsed_patch = SegmentPatch.parse_end(end_line)
    assert parsed_patch.id == patch.id
    assert parsed_patch.reason == patch.reason


def test_parse_patch_directive():
    patch = StatementPatch(
        id="ID", old=r"foo\((\w+)\)", new=r"bar(\1)", reason="Reason"
    )
    line = patch.render()
    parsed_patch = parse_patch_directive(line)
    assert isinstance(parsed_patch, StatementPatch)
    assert parsed_patch == patch

    patch = SegmentPatch(id="SEG_ID", reason="Reason")
    begin_line = patch.render_begin()
    parsed_patch = parse_patch_directive(f"   // {begin_line}")
    assert isinstance(parsed_patch, SegmentPatch)
    assert parsed_patch.id == patch.id
    assert parsed_patch.reason == patch.reason
