# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang
#         Shixuan Chen

"""
Base class for test cases.
"""

from typing import Any

import comopy.spyre as sr
from comopy.ir import IRStage
from comopy.ir.circt_ir import ir_to_str
from comopy.simulator import BaseSimulator, SimulatorStage
from comopy.spyre import SRStage
from comopy.translator import BaseTranslator, TranslatorStage
from comopy.utils import JobPipeline, match_lines


class BaseTestCase:
    """Base class for test cases."""

    def check_constraints(self, top: sr.RawModule) -> None:
        assert isinstance(top, sr.RawModule)
        pipeline = JobPipeline(SRStage(), IRStage())
        pipeline(top)

    def simulate(
        self, top: sr.RawModule, tv: list, init: dict[str, Any] = {}
    ) -> None:
        assert isinstance(top, sr.RawModule)
        if not tv:
            raise RuntimeError(f"No TV for DUT module {top}.")
        io = self.__get_tv_io(tv)

        pipeline = JobPipeline(SRStage(), IRStage(), SimulatorStage())
        pipeline(top)

        self.__check_module_io(top, io)
        self.__init_data(top, init)
        self.__run_ticks(top, io, tv)

    def __get_tv_io(self, tv: list) -> sr.IOStruct:
        io = tv[0]
        if not isinstance(io, sr.IOStruct):
            raise RuntimeError("No IOStruct at TV[0].")
        for i, data in enumerate(tv[1:], 1):
            if not io.match_data(data):
                io_cls = io.__class__.__name__
                raise RuntimeError(f"TV[{i}] doesn't match {io_cls}: {data}")
        return io

    def __check_module_io(self, top: sr.RawModule, io: sr.IOStruct) -> None:
        if not io.match_module_io(top):
            io_cls = io.__class__.__name__
            raise RuntimeError(
                f"{io_cls}() at TV[0] doesn't match module {top}."
            )

    def __init_data(self, top: sr.RawModule, init: dict[str, Any]) -> None:
        root = top.node
        assert isinstance(root, sr.CircuitNode)
        assert root.is_root
        for name, value in init.items():
            node = root.get_element(name)
            assert isinstance(node, sr.CircuitNode)
            obj = node.obj
            assert isinstance(obj, sr.SignalArray)
            obj.read_mem(value)

    def __run_ticks(
        self, top: sr.RawModule, io: sr.IOStruct, tv: list
    ) -> None:
        sim = top.simulator
        assert isinstance(sim, BaseSimulator)
        sim.start()
        for i, data in enumerate(tv[1:], 1):
            io.assign_inputs(top, data)
            assert isinstance(top, sr.RawModule)
            if isinstance(top, sr.Module):
                sim.tick()
            else:
                sim.evaluate()
            try:
                io.verify_outputs(top, data)
            except Exception as e:
                raise RuntimeError(f"{e} : TV[{i}] {data}")
        sim.stop()

    def translate(self, top: sr.RawModule, match: str) -> None:
        assert isinstance(top, sr.RawModule)
        pipeline = JobPipeline(SRStage(), IRStage(), TranslatorStage())
        pipeline(top)

        trans = top.translator
        assert isinstance(trans, BaseTranslator)
        sv = trans.emit()
        assert isinstance(sv, str)
        match_lines(sv, match)

    def check_mlir(self, top: sr.RawModule, match: str) -> None:
        assert isinstance(top, sr.RawModule)
        pipeline = JobPipeline(SRStage(), IRStage())
        tree = pipeline(top)

        mlir = ir_to_str(tree.ir_top)
        assert isinstance(mlir, str)
        match_lines(mlir, match)
