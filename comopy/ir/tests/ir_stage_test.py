# Tests for IRStage
#

import pytest

import comopy.testcases.ex_HDLBits_no_conn as ex
from comopy import SRStage
from comopy.ir.ir_stage import IRStage


def test_IRStage_error():
    s = IRStage()
    with pytest.raises(TypeError, match="input must be a SPYRE CircuitNode"):
        s(1)

    tree = SRStage()(ex.Wire1())
    with pytest.raises(ValueError, match="input must be the root"):
        s(tree.elements[0])
