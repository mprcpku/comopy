# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

""" Event-driven simulator that runs the Python code of a SPYRE module.
"""

from itertools import chain
from typing import Sequence

import comopy.spyre as sr

from .base_simulator import BaseSimulator

DEBUG_EVAL = False
# DEBUG_EVAL = True


class EventSimulator(BaseSimulator):
    """Event-driven simulator that runs the Python code of a module.

    Evaluates the module using a zero-delay simulation model.
    Inputs should be set on inactive clock edges. Any input triggered on
    an active clock edge will be counted into the sampling of flip-flops in
    this zero-delay model, which is impractical in real hardware.
    """

    _module_node: sr.CircuitNode
    _module: sr.RawModule
    _evaluated: bool
    _all_edges: set[str]
    _in_port_bits: dict[str, int]  # port name -> saved value
    _out_port_bits: dict[str, int]  # port name -> saved value
    _nba_updates: list[sr.Behavior]

    def __init__(self, module_node: sr.CircuitNode) -> None:
        assert isinstance(module_node, sr.CircuitNode)
        assert module_node.is_assembled_module
        assert isinstance(module_node.obj, sr.RawModule)
        self._module_node = module_node
        self._module = module_node.obj
        self._evaluated = False
        self._all_edges = self.__get_all_edges()
        self._in_port_bits = {}
        self._out_port_bits = {}
        self._nba_updates = []

    def __get_all_edges(self) -> set[str]:
        all_edges = set()
        for block in self._module_node.seq_blocks:
            assert isinstance(block, sr.Behavior)
            assert block.kind == sr.Behavior.Kind.SEQ_BLOCK
            all_edges.update(block.edges.pos_edges)
            all_edges.update(block.edges.neg_edges)
        return all_edges

    @property
    def module(self) -> sr.RawModule:
        return self._module

    def start(self) -> None:
        """Start the simulation."""
        assert self._module_node.is_root
        assert not self._module.simulating
        for node in self._module_node:
            node.obj.simulating = True
        self._init_all_module_ports()

    def _init_all_module_ports(self) -> None:
        """Initialize all module ports. Internal use only for start()."""
        from .scheduled_simulator import ScheduledSimulator

        assert self._module.simulating
        for inst_block in self._module_node.inst_blocks:
            assert isinstance(inst_block, sr.Behavior)
            assert isinstance(inst_block.inst, sr.ModuleInst)
            submodule = inst_block.inst.module_obj
            assert isinstance(submodule, sr.RawModule)
            simulator = submodule.simulator
            assert isinstance(simulator, (EventSimulator, ScheduledSimulator))
            simulator._init_all_module_ports()
        self._evaluated = True
        self.__init_ports()

    def __init_ports(self) -> None:
        for port in self._module.all_ports:
            assert port.is_port
            assert isinstance(port, (sr.Wire, sr.PackedStruct))
            assert not port.is_inout_port, "UNIMPLEMENTED"
            if port.is_input_port:
                self._in_port_bits[port.name] = port.data_bits.unsigned
            if port.is_output_port:
                self._out_port_bits[port.name] = port.data_bits.unsigned

    def stop(self) -> None:
        """Stop the simulation."""
        assert self._module_node.is_root
        assert self._module.simulating
        for node in self._module_node:
            node.obj.simulating = False

    def evaluate(self) -> set[str]:
        """Evaluate the circuit and return the set of triggered signals."""
        assert self._module.simulating
        assert not self._nba_updates
        self.__save_ports(self._out_port_bits)
        active = self.__triggered_ports(self._in_port_bits)
        active_edges, active_seq_blocks = self.__active_seqs(active)

        # Data signals must hold while edge triggered
        if active_edges:
            non_edge_active = active - self._all_edges
            if non_edge_active:
                edges = ", ".join(f"'{s}'" for s in sorted(active_edges))
                signals = ", ".join(f"'{s}'" for s in sorted(non_edge_active))
                raise RuntimeError(
                    f"Data hold violation in {self._module_node.full_name}: "
                    f"{signals} changed while {edges} triggered."
                )

        # Evaluate constant blocks (no reads).
        m = self._module_node
        non_seq_blocks = chain(m.conn_blocks, m.comb_blocks, m.inst_blocks)
        for block in non_seq_blocks:
            if not block.deps.reads:
                active |= self.__eval_non_seq(block)

        # Evaluate all blocks and submodules triggered by active signals.
        # Evaluate RHS for @seq blocks only once per cycle (edge).
        # A submodule may be evaluated multiple times, but the edges
        # for its @seq blocks are triggered only once per cycle.
        while active:
            triggered = set()
            non_seq_blocks = chain(m.conn_blocks, m.comb_blocks, m.inst_blocks)
            for block in non_seq_blocks:
                if block.deps.reads & active:
                    triggered |= self.__eval_non_seq(block)
            for block in active_seq_blocks:
                if block.deps.reads & active:
                    if block not in self._nba_updates:
                        self.__eval_seq(block)
                        self._nba_updates.append(block)
            if DEBUG_EVAL:
                print(f"  {active} => {triggered}")
            active = triggered

            # If all signals are stable, update non-blocking assignments (NBAs)
            # for @seq blocks. The new values of the flip-flops may trigger
            # further evaluation of combinational logic.
            if not active:
                active |= self.__nba_update(self._nba_updates)
                if DEBUG_EVAL and self._nba_updates:
                    print(f"NBA => {active}")
                self._nba_updates.clear()
                active_seq_blocks.clear()

        if DEBUG_EVAL:
            print(f"----Module evaluated: {self._module_node.full_name}----")
        self.__save_ports(self._in_port_bits)
        return self.__triggered_ports(self._out_port_bits)

    def __save_ports(self, saved_ports: dict[str, int]) -> None:
        for name in saved_ports:
            port = getattr(self._module, name, None)
            assert isinstance(port, sr.CircuitObject) and port.is_port
            assert isinstance(port, (sr.Wire, sr.PackedStruct))
            saved_ports[name] = port.data_bits.unsigned

    def __triggered_ports(self, saved_ports: dict[str, int]) -> set[str]:
        triggered = set()
        for name in saved_ports:
            port = getattr(self._module, name, None)
            assert isinstance(port, sr.CircuitObject) and port.is_port
            assert isinstance(port, (sr.Wire, sr.PackedStruct))
            if port.data_bits.unsigned != saved_ports[name]:
                triggered.add(name)
        return triggered

    def __active_seqs(
        self, active_inputs: set[str]
    ) -> tuple[set[str], list[sr.Behavior]]:
        active_edges = set()
        active_blocks = {}  # Deduplicate blocks by ID
        for block in self._module_node.seq_blocks:
            assert isinstance(block, sr.Behavior)
            assert block.kind == sr.Behavior.Kind.SEQ_BLOCK

            for port in block.edges.pos_edges:
                if port in active_inputs and self._in_port_bits[port] == 0:
                    active_edges.add(port)
                    if block.id not in active_blocks:
                        active_blocks[block.id] = block

            for port in block.edges.neg_edges:
                if port in active_inputs and self._in_port_bits[port] == 1:
                    active_edges.add(port)
                    if block.id not in active_blocks:
                        active_blocks[block.id] = block

        return active_edges, list(active_blocks.values())

    def __eval_non_seq(self, block: sr.Behavior) -> set[str]:
        if DEBUG_EVAL:
            print(f"  {block.id} : {block.deps}")
        writes = block.deps.writes
        self.__save_signals(writes)
        if block.kind == sr.Behavior.Kind.COMB_BLOCK:
            assert callable(block.func)
            block.func(self._module)
        elif block.kind == sr.Behavior.Kind.CONNECTION:
            assert callable(block.func)
            block.func()
        else:
            assert block.kind == sr.Behavior.Kind.MODULE_INST
            assert isinstance(block.inst, sr.ModuleInst)
            submodule = block.inst.module_obj
            assert isinstance(submodule, sr.RawModule)
            assert isinstance(submodule.simulator, BaseSimulator)
            submodule.simulator.evaluate()
        return self.__triggered_signals(writes)

    def __save_signals(self, sig_names: set[str]) -> None:
        for name in sig_names:
            signal = self.__get_signal(name)
            signal.save()

    def __triggered_signals(self, sig_names: set[str]) -> set[str]:
        triggered = set()
        for name in sig_names:
            signal = self.__get_signal(name)
            if signal.changed():
                triggered.add(name)
        return triggered

    def __get_signal(self, name: str) -> sr.Signal | sr.SignalArray:
        module_obj = self._module
        if "." in name:
            inst_name, name = name.split(".", 1)
            assert "." not in name
            obj = getattr(self._module, inst_name, None)
            assert isinstance(obj, sr.RawModule)
            module_obj = obj
        signal = getattr(module_obj, name, None)
        assert isinstance(signal, (sr.Signal, sr.SignalArray))
        return signal

    def __eval_seq(self, block: sr.Behavior) -> None:
        if DEBUG_EVAL:
            print(f"  {block.id} : {block.deps}")
        assert block.kind == sr.Behavior.Kind.SEQ_BLOCK
        assert callable(block.func)
        block.func(self._module)

    def __nba_update(
        self, active_seq_blocks: Sequence[sr.Behavior]
    ) -> set[str]:
        triggered = set()
        for block in active_seq_blocks:
            assert isinstance(block, sr.Behavior)
            assert block.kind == sr.Behavior.Kind.SEQ_BLOCK
            writes = block.deps.writes
            for name in writes:
                signal = getattr(self._module, name, None)
                assert isinstance(signal, (sr.Signal, sr.SignalArray))
                signal.flip()
            if DEBUG_EVAL:
                print(f"  {block.id} : {block.deps} (flipped)")
            triggered |= writes
        return triggered

    def tick(self) -> None:
        """Run one clock cycle."""
        assert self._module_node.is_root
        if not isinstance(self._module, sr.Module):
            raise RuntimeError("tick() requires a Module with clock")
        self._module.clk /= 0
        self.evaluate()
        self._module.clk /= 1
        self.evaluate()
