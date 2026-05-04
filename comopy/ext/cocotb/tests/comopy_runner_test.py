# Tests for ComopyRunner
#

from pathlib import Path

import pytest

from comopy.ext.cocotb.comopy_runner import ComopyRunner
from comopy.spyre import AsyncResetModule, SyncResetModule


class NotModule:
    pass


def test_build_errors():
    runner = ComopyRunner()

    TESTS_DIR = Path(__file__).parent
    BUILD_DIR = TESTS_DIR / "sim_build"

    with pytest.raises(ValueError, match="hdl_toplevel argument is required"):
        runner.build(build_dir=BUILD_DIR)

    with pytest.raises(ValueError, match="Cannot find class 'Missing'"):
        runner.build(hdl_toplevel="Missing", build_dir=BUILD_DIR)

    with pytest.raises(ValueError, match="be a subclass .* got 'NotModule'"):
        runner.build(hdl_toplevel="NotModule", build_dir=BUILD_DIR)


def test_execute_errors():
    runner = ComopyRunner()

    TESTS_DIR = Path(__file__).parent
    BUILD_DIR = TESTS_DIR / "sim_build"

    with pytest.raises(RuntimeError, match="Make sure build.* called"):
        runner.test(
            hdl_toplevel="AsyncResetModule",
            test_module=__name__,
            build_dir=BUILD_DIR,
        )

    runner.build(hdl_toplevel="AsyncResetModule", build_dir=BUILD_DIR)
    with pytest.raises(RuntimeError, match="mismatch: .* 'Sync.*Async"):
        runner.test(
            hdl_toplevel="SyncResetModule",
            test_module=__name__,
            build_dir=BUILD_DIR,
        )
