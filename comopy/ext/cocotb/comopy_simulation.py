# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
"""

import heapq

import cocotb
from cocotb._outcomes import Error

import comopy.spyre as sr

from . import cocotb_sim_shim
from .module_handle import ModuleHandle
from .signal_handle import SignalHandle


def run_simulation() -> None:
    """Simulation main loop: drive all registered GPI callbacks until complete.

    Follows the design of the Verilator main loop:
        # src/cocotb/share/lib/verilator/verilator.cpp

        while (!Verilated::gotFinish()):
            # Delta cycle: evaluate design and settle signal values
            do:
                do:
                    eval_step()
                    callValueCbs()            # Signal change callbacks
                while (evalNeeded())

                callCbs(cbReadWriteSynch)     # sim_context.rw_sync_callbacks
                callValueCbs()
            while (evalNeeded())

            eval_end_step()

            # ReadOnly phase: signals are stable
            callCbs(cbReadOnlySynch)          # sim_context.readonly_callbacks

            # Calculate next event time
            next_time = min(cbNextDeadline(), # cocotb timers
                           circuitEventTime)

            if no more events:
                break

            # Advance simulation time
            main_time = next_time

            # Next timestep phase
            callCbs(cbNextSimTime)            # sim_context.next_step_callbacks
            callValueCbs()

            # Fire timed callbacks at beginning of timestep
            callTimedCbs()                    # sim_context.timed_callbacks
                                              #   → _sim_react
                                              #   → _event_loop
            callValueCbs()
    """
    # Get the simulation context.
    sim_context = cocotb_sim_shim.sim_context

    # Get the ComoPy simulator.
    assert isinstance(sim_context.root_handle, ModuleHandle)
    top_module = sim_context.root_handle.sr_module
    assert isinstance(top_module, sr.RawModule)
    simulator = top_module.simulator

    # Start the simulator.
    simulator.start()
    sim_context.running = True

    # Main simulation loop
    while sim_context.running:
        # ReadWrite phase: cocotb writes signals (dut.x.value = ...).
        _fire_phase_callbacks(sim_context.rw_sync_callbacks)

        # Check input changes and fire triggered callbacks (e.g., RisingEdge).
        _settle_value_callbacks()

        # Evaluate and propagate signal values through the circuit.
        # If the simulator raises (e.g. data hold violation), inject the
        # exception into cocotb's running test so it is scored correctly
        # (honours expect_error / expect_fail), then stop the loop.
        try:
            simulator.evaluate()
        except Exception as e:
            cocotb.log.warning("Simulator raised an exception.", exc_info=e)
            cocotb._regression_manager._running_test.abort(Error(e))
            cocotb._scheduler_inst._event_loop()
            break

        # Check registered signals for value changes and fire callbacks.
        _settle_value_callbacks()

        # ReadOnly phase: cocotb reads stable outputs (assertions, sampling).
        _fire_phase_callbacks(sim_context.readonly_callbacks)

        # Skip cancelled timed entries at the top of the heap.
        _timed_callbacks = sim_context.timed_callbacks
        while _timed_callbacks and _timed_callbacks[0][2] is None:
            heapq.heappop(_timed_callbacks)

        # Exit when all test coroutines have completed (no more timed events).
        if not _timed_callbacks:
            break

        # Advance simulation time to the next timed event deadline.
        deadline, _seq, func, args, _ = heapq.heappop(_timed_callbacks)
        sim_context.sim_time = deadline

        # NextTimeStep phase: prepare for new timestep.
        _fire_phase_callbacks(sim_context.next_step_callbacks)

        # Timed callback: resume suspended coroutines.
        if func is not None:
            func(*args)

    # Stop the simulator.
    simulator.stop()
    sim_context.running = False


def _fire_phase_callbacks(queue: list[list]) -> None:
    """Fire all callbacks in queue."""
    # Collect pending entries and clear list.
    pending = queue[:]
    queue.clear()

    # Fire all pending callbacks, skipping cancelled entries.
    for entry in pending:
        func = entry[0]
        if func is not None:
            func(*entry[1])


def _settle_value_callbacks() -> None:
    """Check all registered signals and fire triggered callbacks."""
    sim_context = cocotb_sim_shim.sim_context
    for signal in sim_context.value_change_callbacks:
        if signal.changed():
            _fire_value_change(signal)
            signal.save()


def _fire_value_change(signal: SignalHandle) -> None:
    """Fire callbacks registered for signal value change."""
    sim_context = cocotb_sim_shim.sim_context
    entries = sim_context.value_change_callbacks.get(signal)
    if not entries:
        return

    # Collect pending entries and clear list.
    pending = entries[:]
    entries.clear()

    # Fire triggered callbacks, keep untriggered entries.
    for entry in pending:
        func = entry[0]
        if func is None:
            continue  # skip cancelled entries
        edge = entry[1]
        if signal.is_edge(edge):
            # Fire one-shot callback
            func(*entry[2])
        else:
            # Not triggered, add back to list
            entries.append(entry)
