# Tests for VerilogPatcher
#

from comopy.translator.verilog_patcher import _normalize_hex_literals


def test_normalize_index():
    # Index
    assert _normalize_hex_literals("x[32'h10]") == "x[16]"

    # Part-select
    assert _normalize_hex_literals("x[32'h0 +: 8]") == "x[0 +: 8]"

    # Expression with single i32
    assert _normalize_hex_literals("x[N + 32'h1]") == "x[N + 1]"
    assert _normalize_hex_literals("x[s + 32'h1 +: 1]") == "x[s + 1 +: 1]"

    # Expression with multiple i32
    assert _normalize_hex_literals("x[N * 32'h2 + 32'h1]") == "x[N * 2 + 1]"

    # Nested subscript
    assert _normalize_hex_literals("x[y[32'h4] -: 1]") == "x[y[4] -: 1]"
    assert _normalize_hex_literals("x[y[32'h4] + 32'h1]") == "x[y[4] + 1]"
    line = _normalize_hex_literals("x[y[32'h4 + 32'h2] + z[32'h1] * 32'h2]")
    assert line == "x[y[4 + 2] + z[1] * 2]"

    # No i32
    line = _normalize_hex_literals("x[4'h1 * 4'h2 + 4'h1 +: 1]")
    assert line == "x[4'h1 * 4'h2 + 4'h1 +: 1]"


def test_normalize_shamt():
    # Left shift
    assert _normalize_hex_literals("<< {4'h2}") == "<< 2"

    # Right shift
    assert _normalize_hex_literals(">> {8'hF}") == ">> 15"

    # Arithmetic right shift
    assert _normalize_hex_literals(">>> {16'h1}") == ">>> 1"

    # Multiple shifts
    line = _normalize_hex_literals("a << {4'h2} + b >> {8'h3}")
    assert line == "a << 2 + b >> 3"

    # Continuous shifts
    line = _normalize_hex_literals("y = x << {4'hA} >>> {8'h10}")
    assert line == "y = x << 10 >>> 16"

    # Mixed with index hex (both should be normalized)
    assert _normalize_hex_literals("x[32'h4] << {8'h2}") == "x[4] << 2"
    assert _normalize_hex_literals("x[y << {8'h2}]") == "x[y << 2]"
