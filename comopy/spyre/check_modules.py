# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Check module constraints after assembly.
"""

from comopy.utils import BasePass, SRCheckError

from .circuit_node import CircuitNode
from .raw_module import RawModule


class CheckModules(BasePass):
    """A pass that invokes checkers for all modules in a circuit tree."""

    def __call__(self, tree: CircuitNode) -> CircuitNode:
        assert isinstance(tree, CircuitNode)
        assert tree.is_root and tree.is_assembled_module

        # DFS pre-order: parent parameters are validated before child modules.
        for node in tree.iter_dfs(RawModule):
            module = node.obj
            assert isinstance(module, RawModule) and module.assembled
            try:
                module.check_constraints()
            except Exception as e:
                raise SRCheckError(
                    module.__class__.__name__, node.full_name
                ) from e

        return tree
