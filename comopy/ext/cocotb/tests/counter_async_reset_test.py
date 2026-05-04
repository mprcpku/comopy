# Test cocotb runner for sequential logic: 4-bit counter with async reset.
#

from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import (
    ClockCycles,
    FallingEdge,
    ReadOnly,
    RisingEdge,
    Timer,
)

from comopy.ext.cocotb import get_runner


@cocotb.test()
async def t_counting(dut):
    """Basic counting with clock edge"""
    # Start the clock.
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())

    # Reset the counter.
    dut.rst_n.value = 0
    await RisingEdge(dut.clk)
    await ReadOnly()  # Wait for stable outputs.
    assert dut.count.value == 0  # Sequential output
    assert dut.skipped.value == 0  # Combinational output

    # Keep reset asserted for 2 more clock cycles.
    await ClockCycles(dut.clk, 2)
    await ReadOnly()
    assert dut.count.value == 0
    assert dut.skipped.value == 0

    # Release reset and count for 3 clock cycles.
    await Timer(1, unit="ns")  # Advance time to leave ReadOnly phase.
    dut.rst_n.value = 1
    dut.enable.value = 1
    await RisingEdge(dut.clk)
    assert dut.count.value == 0  # Seq: need delta step to update
    assert dut.skipped.value == 0  # Comb: should update immediately
    await Timer(1, unit="ns")  # Wait for sequential output to settle.
    assert dut.count.value == 1
    assert dut.skipped.value == 0

    await RisingEdge(dut.clk)
    assert dut.count.value == 1
    assert dut.skipped.value == 0
    await FallingEdge(dut.clk)  # Read on the falling edge.
    assert dut.count.value == 2
    assert dut.skipped.value == 0

    await RisingEdge(dut.clk)
    assert dut.count.value == 2
    assert dut.skipped.value == 0
    await ReadOnly()  # Read in ReadOnly phase.
    assert dut.count.value == 3
    assert dut.skipped.value == 0

    # Count for 3 more cycles.
    await ClockCycles(dut.clk, 3)
    assert dut.count.value == 5
    assert dut.skipped.value == 0
    await ReadOnly()
    assert dut.count.value == 6
    assert dut.skipped.value == 0

    # Disable counting and verify combinational output.
    await Timer(1, unit="ns")  # Advance time to leave ReadOnly phase.
    dut.enable.value = 0
    await RisingEdge(dut.clk)
    assert dut.count.value == 6
    assert dut.skipped.value == 1
    await ReadOnly()
    assert dut.count.value == 6
    assert dut.skipped.value == 1


@cocotb.test()
async def t_async_reset(dut):
    """Async reset: rst_n deasserted mid-cycle resets immediately."""
    # Start the clock.
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())

    # Reset the counter synchronously.
    dut.rst_n.value = 0
    await RisingEdge(dut.clk)
    dut.enable.value = 1
    await ReadOnly()
    assert dut.count.value == 0  # Seq: reset holds count at 0.
    assert dut.skipped.value == 0  # Comb: rst_n=0 → skipped=0.

    # Keep reset asserted for 2 more clock cycles.
    await ClockCycles(dut.clk, 2)
    await ReadOnly()
    assert dut.count.value == 0
    assert dut.skipped.value == 0

    # Release reset between clock edges.
    await Timer(1, unit="ns")  # Advance time to leave ReadOnly phase.
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    assert dut.count.value == 0  # Seq: not yet updated at posedge.
    assert dut.skipped.value == 0  # Comb: rst_n=1, enable=1 → skipped=0.
    await Timer(1, unit="ns")  # Wait for sequential output to settle.
    assert dut.count.value == 1
    assert dut.skipped.value == 0

    await RisingEdge(dut.clk)
    assert dut.count.value == 1  # Seq: not yet updated.
    assert dut.skipped.value == 0  # Comb: rst_n=1, enable=1 → skipped=0.
    await ReadOnly()
    assert dut.count.value == 2  # Seq: settled at ReadOnly.
    assert dut.skipped.value == 0

    # Deassert rst_n mid-cycle: take effect immediately.
    await Timer(1, unit="ns")  # Advance time to leave ReadOnly phase.
    dut.rst_n.value = 0
    await ReadOnly()
    assert dut.count.value == 0  # Seq: reset takes effect immediately.
    assert dut.skipped.value == 0  # Comb: rst_n=0 → skipped=0.

    # Next rising edge: still resetting
    await RisingEdge(dut.clk)
    await Timer(1, unit="ns")  # Wait for sequential output to settle.
    assert dut.count.value == 0  # Seq: stay at 0 while rst_n is deasserted.
    assert dut.skipped.value == 0

    # Release reset and verify counting resumes.
    dut.rst_n.value = 1
    await ReadOnly()
    assert dut.count.value == 0  # Seq: still at 0 until next clock edge.
    assert dut.skipped.value == 0
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert dut.count.value == 1  # Seq: count increments at clock edge.
    assert dut.skipped.value == 0


# Cocotb test entry point
@pytest.mark.parametrize("sim", ["verilator", "icarus", "comopy"])
def test_counter_sync_reset_cocotb(sim):
    # Import the top-level SPYRE module for ComoPy testing.
    from .sr_counter_async_reset import CounterAsyncReset

    TESTS_DIR = Path(__file__).parent
    sources = (TESTS_DIR / "counter_async_reset.sv",)

    runner = get_runner(sim)
    runner.build(
        sources=sources,
        hdl_toplevel="CounterAsyncReset",
        always=True,
        build_dir=TESTS_DIR / "sim_build",
    )

    runner.test(
        hdl_toplevel="CounterAsyncReset",
        test_module=__name__,
        test_filter="t_counting|t_async_reset",
        test_dir=TESTS_DIR,
        build_dir=TESTS_DIR / "sim_build",
    )


@cocotb.test(expect_error=RuntimeError)
async def t_data_hold_violation(dut):
    """Data hold violation

    Writing on the falling edge of rst_n can cause the ComoPy simulator
    to raise a data hold violation error.

    This test is only meaningful for the ComoPy simulator.
    """
    # Start the clock.
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())

    # Reset the counter to a known state.
    dut.rst_n.value = 0
    await RisingEdge(dut.clk)

    # Release reset safely between clock edges.
    await Timer(1, unit="ns")
    dut.rst_n.value = 1
    dut.enable.value = 1
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert dut.count.value == 1
    assert dut.skipped.value == 0

    # Write enable=0 on the falling edge of rst_n.
    await Timer(1, unit="ns")  # Advance time to leave ReadOnly phase.
    dut.rst_n.value = 0
    dut.enable.value = 0  # Violating write: same evaluate() as rst_n negedge
    await ReadOnly()  # Wait to call evaluate().


# Cocotb test entry point
def test_data_hold_violation_comopy():
    # Import the top-level SPYRE module for ComoPy testing.
    from .sr_counter_async_reset import CounterAsyncReset

    TESTS_DIR = Path(__file__).parent

    runner = get_runner("comopy")
    runner.build(
        hdl_toplevel="CounterAsyncReset",
        always=True,
        build_dir=TESTS_DIR / "sim_build",
    )

    runner.test(
        hdl_toplevel="CounterAsyncReset",
        test_module=__name__,
        test_filter="t_data_hold_violation",
        test_dir=TESTS_DIR,
        build_dir=TESTS_DIR / "sim_build",
    )
