# Tests for SRStage
#

import pytest

from comopy.spyre.circuit_node import CircuitNode
from comopy.spyre.raw_module import RawModule
from comopy.spyre.sr_stage import SRStage


def test_SRStage():
    m = RawModule(name="Top")
    assert not m.assembled
    tree = SRStage()(m)
    assert m.assembled
    assert not m.simulating
    assert isinstance(tree, CircuitNode)
    assert tree.obj is m
    assert tree.owner is None
    assert tree.elements == ()
    assert tree.level == 0
    assert tree.name == "Top"
    assert tree.full_name == "Top"
    assert tree.top is tree
    assert tree.comb_blocks == ()
    assert tree.seq_blocks == ()
    assert tree.is_root
    assert tree.is_assembled_module

    s = SRStage()
    with pytest.raises(TypeError, match="expects a SPYRE module or package"):
        s(1)
