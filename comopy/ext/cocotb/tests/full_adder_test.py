# Test cocotb runner for combinational logic: 4-bit full adder.
#

from pathlib import Path

import cocotb
import pytest
from cocotb.triggers import ReadOnly, Timer

from comopy.ext.cocotb import get_runner


@cocotb.test()
async def t_no_carry(dut):
    """Basic signal assignment and reading with no carry"""
    # ReadOnly() trigger (read-only phase when outputs are stable)
    dut.a.value = 0x1
    dut.b.value = 0x2
    dut.cin.value = 0
    await ReadOnly()
    assert dut.sum.value == 0x3
    assert dut.cout.value == 0

    # Advance one step to leave ReadOnly phase before next write.
    await Timer(1, unit="step")

    # Timer(1, "step") trigger
    dut.a.value = 0x3
    dut.b.value = 0x4
    dut.cin.value = 0
    await Timer(1, unit="step")
    assert dut.sum.value == 0x7
    assert dut.cout.value == 0

    # Timer(1, "ns") trigger
    dut.a.value = 0x0
    dut.b.value = 0x0
    dut.cin.value = 0
    await Timer(1, unit="ns")
    assert dut.sum.value == 0x0
    assert dut.cout.value == 0


@cocotb.test()
async def t_carry_in(dut):
    """Carry-in propagation with cin=1"""
    # Timer(1, "ns") trigger
    dut.a.value = 0x1
    dut.b.value = 0x2
    dut.cin.value = 1
    await Timer(1, unit="ns")
    assert dut.sum.value == 0x4
    assert dut.cout.value == 0

    # Timer(1, "step") trigger
    dut.a.value = 0x7
    dut.b.value = 0x7
    dut.cin.value = 1
    await Timer(1, unit="step")
    assert dut.sum.value == 0xF
    assert dut.cout.value == 0

    # ReadOnly() trigger
    dut.a.value = 0x3
    dut.b.value = 0x4
    dut.cin.value = 1
    await ReadOnly()
    assert dut.sum.value == 0x8
    assert dut.cout.value == 0


@cocotb.test()
async def t_carry_out(dut):
    """Carry-out generation when sum overflows"""
    # Timer(1, "step") trigger
    dut.a.value = 0xF
    dut.b.value = 0x1
    dut.cin.value = 0
    await Timer(1, unit="step")
    assert dut.sum.value == 0x0
    assert dut.cout.value == 1

    # ReadOnly() trigger
    dut.a.value = 0xF
    dut.b.value = 0xF
    dut.cin.value = 0
    await ReadOnly()
    assert dut.sum.value == 0xE
    assert dut.cout.value == 1

    # Advance one step before next write.
    await Timer(1, unit="step")

    # Timer(1, "ns") trigger
    dut.a.value = 0xF
    dut.b.value = 0x0
    dut.cin.value = 1
    await Timer(1, unit="ns")
    assert dut.sum.value == 0x0
    assert dut.cout.value == 1

    # ReadOnly() trigger
    dut.a.value = 0x8
    dut.b.value = 0x8
    dut.cin.value = 0
    await ReadOnly()
    assert dut.sum.value == 0x0
    assert dut.cout.value == 1


# Cocotb test entry point
@pytest.mark.parametrize("sim", ["verilator", "icarus", "comopy"])
def test_full_adder_cocotb(sim):
    # Import the top-level SPYRE module for ComoPy testing.
    from .sr_full_adder import FullAdder

    TESTS_DIR = Path(__file__).parent
    sources = (TESTS_DIR / "full_adder.sv",)

    runner = get_runner(sim)
    runner.build(
        sources=sources,
        hdl_toplevel="FullAdder",
        always=True,
        build_dir=TESTS_DIR / "sim_build",
    )

    runner.test(
        hdl_toplevel="FullAdder",
        test_module=__name__,
        test_dir=TESTS_DIR,
        build_dir=TESTS_DIR / "sim_build",
    )
