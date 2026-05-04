# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
In-process replacement for the ``cocotb.simulator`` C extension.

This module is injected into ``sys.modules["cocotb.simulator"]`` so that
cocotb's scheduler and regression manager can run in the same process as
the ComoPy simulator, without going through GPI or any external binary.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Any, Callable

from .comopy_sim_handle import ComopySimHandle, ComopySimIterator
from .signal_handle import SignalHandle

# Expose handle types under the name cocotb code expects.
gpi_iterator_hdl = ComopySimIterator
gpi_sim_hdl = ComopySimHandle


# Simulation context
#
@dataclass
class SimulationContext:
    """GPI simulation context: manages time, callbacks, and handles.

    This class centralizes all state that must be reset between independent
    test runs when using ComoPy as an in-process cocotb simulator.
    """

    # Execution state
    running: bool = False
    sim_time: int = 0
    root_handle: ComopySimHandle | None = None

    # Callback sequencing
    seq_counter: int = 0

    # Timed callbacks: min-heap of [time, seq, func, args, handle]
    timed_callbacks: list = field(default_factory=list)

    # Phase callbacks fire in order per timestep:
    # 1. rw_sync: read-write phase for delta cycles
    # 2. readonly: end of delta step, signals stable, no more events
    # 3. next_step: next timestep begins
    rw_sync_callbacks: list[list] = field(default_factory=list)
    readonly_callbacks: list[list] = field(default_factory=list)
    next_step_callbacks: list[list] = field(default_factory=list)

    # Signal-change callbacks: SignalHandle → list[[callback, edge_type, args]]
    value_change_callbacks: dict[SignalHandle, list[list]] = field(
        default_factory=dict
    )


# Module-level singleton context instance
sim_context = SimulationContext()


# Module-level functions
#
def is_running() -> bool:
    return sim_context.running


def get_sim_time() -> tuple[int, int]:
    """Return simulation time as (high32, low32) packed 64-bit steps."""
    return (sim_context.sim_time >> 32, sim_context.sim_time & 0xFFFFFFFF)


def get_simulator_product() -> str:
    return "ComoPy"


def get_simulator_version() -> str:
    import comopy  # noqa: PLC0415

    return getattr(comopy, "__version__", "unknown")


def get_precision() -> int:
    """Return log10 of the time precision (e.g. -12 for picoseconds)."""
    return -12


def get_root_handle(name: str | None) -> ComopySimHandle | None:
    return sim_context.root_handle


def package_iterate() -> ComopySimIterator:
    return ComopySimIterator([])


def set_gpi_log_level(level: int) -> None:
    # ComoPy has no C++ GPI layer.
    # The Python "gpi" logger level is managed entirely by Python's logging
    # framework, so nothing to do here.
    pass


def initialize_logger(log_func: Any, get_logger: Any) -> None:
    # ComoPy has no C++ GPI layer.
    pass


def stop_simulator() -> None:
    sim_context.running = False


def set_sim_event_callback(sim_event_callback: Callable[[str], None]) -> None:
    # Called by cocotb to register a callback for events like $finish.
    # ComoPy has no such events by now.
    pass


# Callback handle
#
class CallbackHandle:
    """Registered callback handle."""

    def __init__(self, cancel_fn: Callable[[], None]) -> None:
        self._cancel = cancel_fn
        self._cancelled = False

    def deregister(self) -> None:
        if not self._cancelled:
            self._cancelled = True
            self._cancel()

    def __eq__(self, other: object) -> bool:
        return self is other

    def __ne__(self, other: object) -> bool:
        return not self.__eq__(other)

    def __hash__(self) -> int:
        return id(self)


# Expose CallbackHandle under the name cocotb code expects.
gpi_cb_hdl = CallbackHandle


# Callback registration
#
def register_timed_callback(
    time: int, func: Callable[..., Any], *args: Any
) -> CallbackHandle:
    sim_context.seq_counter += 1
    callback_time = sim_context.sim_time + time
    entry = [callback_time, sim_context.seq_counter, func, args, None]

    def cancel() -> None:
        entry[2] = None  # mark cancelled

    handle = CallbackHandle(cancel)
    entry[4] = handle
    heapq.heappush(sim_context.timed_callbacks, entry)
    return handle


def register_readonly_callback(
    func: Callable[..., Any], *args: Any
) -> CallbackHandle:
    entry: list = [func, args]

    def cancel() -> None:
        entry[0] = None

    handle = CallbackHandle(cancel)
    sim_context.readonly_callbacks.append(entry)
    return handle


def register_rwsynch_callback(
    func: Callable[..., Any], *args: Any
) -> CallbackHandle:
    entry: list = [func, args]

    def cancel() -> None:
        entry[0] = None

    handle = CallbackHandle(cancel)
    sim_context.rw_sync_callbacks.append(entry)
    return handle


def register_nextstep_callback(
    func: Callable[..., Any], *args: Any
) -> CallbackHandle:
    entry: list = [func, args]

    def cancel() -> None:
        entry[0] = None

    handle = CallbackHandle(cancel)
    sim_context.next_step_callbacks.append(entry)
    return handle


def register_value_change_callback(
    signal: SignalHandle, func: Callable[..., Any], edge: int, *args: Any
) -> CallbackHandle:
    assert isinstance(signal, SignalHandle)
    entry: list = [func, edge, args]

    def cancel() -> None:
        entry[0] = None

    handle = CallbackHandle(cancel)
    sim_context.value_change_callbacks.setdefault(signal, []).append(entry)
    return handle
