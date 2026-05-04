# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Cocotb test runner for ComoPy.
"""

import os
import sys
from pathlib import Path
from typing import Any, List, Mapping, Sequence

try:
    from cocotb_tools.runner import Runner
except ImportError as e:
    raise ImportError(
        "cocotb is required to use the ComoPy cocotb extension. "
        "Install it with: pip install comopy[cocotb]"
    ) from e

import comopy.spyre as sr
from comopy import IRStage, JobPipeline, SimulatorStage, SRStage

from . import cocotb_sim_shim
from .comopy_simulation import run_simulation
from .module_handle import ModuleHandle

PathLike = str | os.PathLike[str]


class ComopyRunner(Runner):
    """Cocotb runner for ComoPy simulator."""

    supported_gpi_interfaces = {"python": ["comopy"]}

    def _simulator_in_path(self) -> None:
        # No external binary needed for ComoPy simulator.
        pass

    def _check_hdl_toplevel_lang(self, hdl_toplevel_lang: str | None) -> str:
        """Check hdl_toplevel_lang argument for test()."""
        # ComoPy only supports "python". Ignore all hdl_toplevel_lang values.
        return "python"

    def _build_command(self) -> List[List[str]]:
        """Return the commands to build the simulation model."""
        # No build commands needed for ComoPy simulator.
        return []

    def build(
        self,
        hdl_library: str = "top",
        verilog_sources: Sequence[Any] = [],
        vhdl_sources: Sequence[Any] = [],
        sources: Sequence[Any] = [],
        includes: Sequence[PathLike] = [],
        defines: Mapping[str, object] = {},
        parameters: Mapping[str, object] = {},
        build_args: Sequence[Any] = [],
        hdl_toplevel: str | None = None,
        always: bool = False,
        build_dir: PathLike = "sim_build",
        clean: bool = False,
        verbose: bool = False,
        timescale: tuple[str, str] | None = None,
        waves: bool = False,
        log_file: PathLike | None = None,
    ) -> None:
        """Build the ComoPy simulator for the top-level SPYRE module.

        Keep the same interface as other cocotb runners.

        All source file parameters are ignored. The top-level class is found
        by name. Make sure it is imported before calling this method.
        """
        if not hdl_toplevel:
            raise ValueError(
                f"{type(self).__qualname__}: "
                "hdl_toplevel argument is required."
            )

        # Find the top-level class by name among all already-imported modules.
        # The test file is expected to import the SPYRE class, so it will be
        # present in sys.modules at this point.
        self._sr_toplevel_cls = self.__find_class_in_modules(hdl_toplevel)
        if self._sr_toplevel_cls is None:
            raise ValueError(
                f"{type(self).__qualname__}: "
                f"Cannot find class {hdl_toplevel!r}. "
                "Make sure the top-level SPYRE class is imported."
            )
        if not issubclass(self._sr_toplevel_cls, sr.RawModule):
            raise ValueError(
                f"{type(self).__qualname__}: "
                f"Top-level SPYRE class {hdl_toplevel!r} must be a subclass "
                "of comopy.spyre.RawModule, "
                f"got {self._sr_toplevel_cls.__qualname__!r}."
            )

        if parameters:
            assert False, "NOT IMPLEMENTED"

        # Assemble the top-level module and set up the ComoPy simulator.
        self._sr_toplevel_module = self.__build_comopy_simulator(
            self._sr_toplevel_cls, hdl_library
        )

        # ComoPy works with Python classes directly; no commands need to
        # be executed. super().build() is called only to record the arguments
        # as instance state for use in test().
        super().build(
            hdl_library=hdl_library,
            verilog_sources=[],
            vhdl_sources=[],
            sources=[],
            includes=[],
            defines={},
            parameters=parameters,
            build_args=build_args,
            hdl_toplevel=hdl_toplevel,
            always=always,
            build_dir=build_dir,
            clean=clean,
            verbose=verbose,
            timescale=timescale,
            waves=waves,
            log_file=log_file,
        )

    @staticmethod
    def __find_class_in_modules(name: str) -> type | None:
        for mod in sys.modules.values():
            cls = getattr(mod, name, None)
            if isinstance(cls, type):
                return cls
        return None

    @staticmethod
    def __build_comopy_simulator(
        hdl_toplevel_cls: type[sr.RawModule],
        top_name: str = "top",
    ) -> sr.RawModule:
        sr_module = hdl_toplevel_cls(name=top_name)
        pipeline = JobPipeline(SRStage(), IRStage(), SimulatorStage())
        pipeline(sr_module)
        return sr_module

    def _test_command(self) -> List[List[str]]:
        """Run the ComoPy in-process simulation and return an empty list.

        Unlike other runners, ComoPy does not launch an external simulator
        process. Instead, this method exploits the fact that ``Runner.test()``
        calls ``_test_command()`` *before* checking the results file, so the
        entire simulation can be executed here as a side effect.

        Returning ``[]`` causes ``Runner._execute()`` to be a no-op, after
        which the normal result-checking logic in ``Runner.test()`` proceeds.
        """

        # Save current environment variables for later restoration.
        saved_env = {k: os.environ.get(k) for k in self.env.keys()}

        # Sync environment variables from self.env to os.environ so cocotb
        # internals can read them via os.getenv().
        for key, value in self.env.items():
            os.environ[key] = value

        # Execute tests in-process.
        self.__execute_test()

        # Restore original environment variables to avoid side effects on
        # subsequent tests (important when running under pytest).
        for key, saved_value in saved_env.items():
            if saved_value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = saved_value

        # No external command needed for ComoPy simulators.
        return []

    def __execute_test(self) -> None:
        """Execute the cocotb test suite in-process.

        Performs cocotb initialization and runs all @cocotb.test()
        coroutines within the current Python process, simulating what
        an external simulator would do.
        """
        # Check hdl_toplevel argument of test() (saved in sim_hdl_toplevel).
        if not hasattr(self, "_sr_toplevel_module"):
            raise RuntimeError(
                f"{type(self).__qualname__}: "
                "Make sure build() is called before test()."
            )
        top_module = self._sr_toplevel_module
        if self.sim_hdl_toplevel != top_module.__class__.__name__:
            raise RuntimeError(
                f"{type(self).__qualname__}: "
                f"hdl_toplevel mismatch: test() got {self.sim_hdl_toplevel!r},"
                f" build() used {top_module.__class__.__name__!r}."
            )

        # Set up the cocotb simulation context with the top-level module.
        root_handle = ModuleHandle(top_module)
        sim_context = cocotb_sim_shim.SimulationContext(
            root_handle=root_handle
        )
        cocotb_sim_shim.sim_context = sim_context

        # Mimic PyGPI entry point loading by directly calling cocotb
        # initialization functions.
        import cocotb._gpi_triggers
        import cocotb._init
        import cocotb.logging
        from cocotb._gpi_triggers import Timer

        # Configure basic logging.
        cocotb.logging._configure(None)

        # Initialize the cocotb package.
        cocotb._init.init_package_from_simulation([])

        # Setup and run a regression.
        cocotb._init.run_regression(None)

        # Reset trigger state for in-process multi-test execution.
        # Refer to cocotb._gpi_triggers._current_gpi_trigger initialization.
        cocotb._gpi_triggers._current_gpi_trigger = Timer(1, "step")

        # Run the simulation.
        run_simulation()

    def _get_include_options(self, includes: Sequence[PathLike]) -> List[str]:
        """Return command-line options for include paths."""
        return []

    def _get_define_options(self, defines: Mapping[str, object]) -> List[str]:
        """Return command-line options for macro definitions."""
        return []

    def _get_parameter_options(
        self, parameters: Mapping[str, object]
    ) -> List[str]:
        """Return command-line options for module parameters."""
        return []


def get_runner(simulator: str) -> Runner:
    """Return an instance of a runner for *simulator*, including "comopy"."""
    if simulator != "comopy":
        # Delegate to the standard get_runner().
        from cocotb_tools.runner import get_runner as std_get_runner

        return std_get_runner(simulator)

    # Inject the shim module to replace cocotb.simulator.
    sys.modules["cocotb.simulator"] = cocotb_sim_shim

    # Update any cached references in already-imported cocotb modules.
    for name, module in sys.modules.items():
        if not name.startswith("cocotb") or not hasattr(module, "simulator"):
            continue
        sim = module.simulator
        if (
            isinstance(sim, type(sys))  # must be a module object
            and getattr(sim, "__name__", None) == "cocotb.simulator"
            and sim is not cocotb_sim_shim
        ):
            setattr(module, "simulator", cocotb_sim_shim)

    # Return the ComoPy runner instance.
    return ComopyRunner()
