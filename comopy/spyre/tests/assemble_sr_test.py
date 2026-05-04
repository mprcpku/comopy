# Tests for AssembleSR
#

import pytest

from comopy.bitvals import ParamConst
from comopy.spyre.assemble_sr import AssembleSR
from comopy.spyre.circuit_node import Behavior, CircuitNode
from comopy.spyre.circuit_object import CircuitObject
from comopy.spyre.package import Package
from comopy.spyre.parameter import LocalParam, ModuleParam
from comopy.spyre.raw_module import RawModule, build, comb, seq
from comopy.spyre.signal import Logic
from comopy.utils import SRAssemblyError


def test_AssembleSR_assemble():
    # Simple root
    top = CircuitObject(name="top")
    assert not top.assembled
    tree = AssembleSR()(top)
    assert not AssembleSR.is_assembling()
    assert top.assembled
    assert isinstance(tree, CircuitNode)
    assert tree.is_root
    assert tree.obj is top
    assert tree.owner is None
    assert tree.level == 0
    assert tree.top is tree

    # Builders & behavioral blocks
    class Top(RawModule):
        def __init__(self, *args, **kwargs):
            super().__init__()
            self.child = CircuitObject()

        @build
        def build_ports(self):
            self.port1 = CircuitObject()

        @build
        def build_logics(self):
            self.logic1 = CircuitObject()

        @comb
        def update1(self):  # pragma: no cover
            ...

        @comb
        def update2(self):  # pragma: no cover
            ...

        @seq
        def update_ff(self):  # pragma: no cover
            ...

    top = Top(name="top")
    assert not top.assembled
    assembler = AssembleSR()
    assert not AssembleSR.is_assembling()
    tree = assembler(top)
    assert not AssembleSR.is_assembling()
    assert top.assembled
    assert isinstance(tree, CircuitNode)
    assert tree.is_root
    assert tree.obj is top
    assert tree.level == 0
    assert tree.top is tree
    assert not top.child.assembled  # No builder for child
    assert hasattr(top, "port1")
    assert top.port1.assembled
    assert top.port1.name == "port1"
    assert hasattr(top, "logic1")
    assert top.logic1.assembled
    assert top.logic1.name == "logic1"
    port1 = tree.elements[0]
    assert port1.obj is top.port1
    assert port1.owner is tree
    assert port1.level == 1
    assert port1.name == "port1"
    assert port1.full_name == "top.port1"
    assert port1.top is tree
    assert not port1.is_root
    logic1 = tree.elements[1]
    assert logic1.obj is top.logic1
    assert logic1.owner is tree
    assert logic1.level == 1
    assert logic1.name == "logic1"
    assert logic1.full_name == "top.logic1"
    assert logic1.top is tree
    assert not logic1.is_root
    assert len(tree.comb_blocks) == 2
    assert tree.comb_blocks[0].func == Top.update1
    assert tree.comb_blocks[0].id == "[comb]update1"
    assert tree.comb_blocks[0].kind == Behavior.Kind.COMB_BLOCK
    assert tree.comb_blocks[0].deps.reads == set()
    assert tree.comb_blocks[0].deps.writes == set()
    assert tree.comb_blocks[1].func == Top.update2
    assert tree.comb_blocks[1].id == "[comb]update2"
    assert tree.comb_blocks[1].kind == Behavior.Kind.COMB_BLOCK
    assert tree.comb_blocks[1].deps.reads == set()
    assert tree.comb_blocks[1].deps.writes == set()
    assert len(tree.seq_blocks) == 1
    assert tree.seq_blocks[0].func == Top.update_ff
    assert tree.seq_blocks[0].id == "[seq]update_ff"
    assert tree.seq_blocks[0].kind == Behavior.Kind.SEQ_BLOCK
    assert tree.seq_blocks[0].deps.reads == set()
    assert tree.seq_blocks[0].deps.writes == set()


def test_AssembleSR_assemble_submodule():
    class Sub(RawModule):
        @build
        def build_all(self):
            self.port = CircuitObject()

        @comb
        def update(self):  # pragma: no cover
            ...

        @seq
        def update_ff(self):  # pragma: no cover
            ...

    class Top(RawModule):
        @build
        def build_all(self):
            self.sub = Sub()
            self.port1 = CircuitObject()

        @comb
        def update(self):  # pragma: no cover
            ...

        @seq
        def update_ff(self):  # pragma: no cover
            ...

    top = Top(name="TOP")
    tree = AssembleSR()(top)
    assert isinstance(tree, CircuitNode)

    # Top module
    assert tree.is_root
    assert tree.level == 0
    assert tree.top is tree
    assert top.port1.assembled
    assert top.port1.name == "port1"
    assert top.sub.assembled
    assert top.sub.name == "sub"
    assert top.sub.port.assembled
    assert top.sub.port.name == "port"
    assert not hasattr(top, "port")
    assert not hasattr(top.sub, "port1")
    assert not hasattr(top.sub, "sub")

    # Submodule
    sub = tree.elements[0]
    assert sub.obj is top.sub
    assert sub.owner is tree
    assert sub.level == 1
    assert sub.full_name == "TOP.sub"
    assert sub.top is tree
    sub_port = sub.elements[0]
    assert sub_port.obj is top.sub.port
    assert sub_port.owner is sub
    assert sub_port.level == 2
    assert sub_port.name == "port"
    assert sub_port.full_name == "TOP.sub.port"
    assert sub_port.top is tree
    assert not sub_port.is_root
    assert len(sub.comb_blocks) == 1
    assert sub.comb_blocks[0].func == Sub.update
    assert sub.comb_blocks[0].id == "[comb]update"
    assert sub.comb_blocks[0].kind == Behavior.Kind.COMB_BLOCK
    assert sub.comb_blocks[0].deps.reads == set()
    assert sub.comb_blocks[0].deps.writes == set()
    assert len(sub.seq_blocks) == 1
    assert sub.seq_blocks[0].func == Sub.update_ff
    assert sub.seq_blocks[0].id == "[seq]update_ff"
    assert sub.seq_blocks[0].kind == Behavior.Kind.SEQ_BLOCK
    assert sub.seq_blocks[0].deps.reads == set()
    assert sub.seq_blocks[0].deps.writes == set()

    # Top port
    port1 = tree.elements[1]
    assert port1.obj is top.port1
    assert port1.owner is tree
    assert port1.level == 1
    assert port1.full_name == "TOP.port1"
    assert port1.top is tree
    assert len(tree.comb_blocks) == 1
    assert tree.comb_blocks[0].func == Top.update
    assert tree.comb_blocks[0].id == "[comb]update"
    assert tree.comb_blocks[0].kind == Behavior.Kind.COMB_BLOCK
    assert tree.comb_blocks[0].deps.reads == set()
    assert tree.comb_blocks[0].deps.writes == set()
    assert len(tree.seq_blocks) == 1
    assert tree.seq_blocks[0].func == Top.update_ff
    assert tree.seq_blocks[0].id == "[seq]update_ff"
    assert tree.seq_blocks[0].kind == Behavior.Kind.SEQ_BLOCK
    assert tree.seq_blocks[0].deps.reads == set()
    assert tree.seq_blocks[0].deps.writes == set()


def test_AssembleSR_assemble_subclass():
    class Common(RawModule):
        @build
        def build_common(self):
            self.port1 = CircuitObject()

        @comb
        def update(self):  # pragma: no cover
            ...

        @seq
        def update_ff(self):  # pragma: no cover
            ...

    class Top(Common):
        @build
        def build_all(self):
            self.port2 = CircuitObject()

        @comb
        def update(self):  # pragma: no cover
            ...

        @seq
        def update_ff(self):  # pragma: no cover
            ...

    top = Top(name="Top")
    tree = AssembleSR()(top)
    assert isinstance(tree, CircuitNode)
    assert tree.is_root
    assert hasattr(top, "build_all")
    assert hasattr(top, "build_common")
    assert hasattr(top, "port1")
    assert top.port1.assembled
    assert top.port1.name == "port1"
    assert top.port2.assembled
    assert top.port2.name == "port2"
    # base class builder first
    port1 = tree.elements[0]
    port2 = tree.elements[1]
    assert port1.obj is top.port1
    assert port1.owner is tree
    assert port1.level == 1
    assert port1.full_name == "Top.port1"
    assert port2.obj is top.port2
    assert port2.owner is tree
    assert port2.level == 1
    assert port2.full_name == "Top.port2"
    assert len(tree.comb_blocks) == 1
    assert tree.comb_blocks[0].func == Top.update
    assert tree.comb_blocks[0].id == "[comb]update"
    assert tree.comb_blocks[0].kind == Behavior.Kind.COMB_BLOCK
    assert tree.comb_blocks[0].deps.reads == set()
    assert tree.comb_blocks[0].deps.writes == set()
    assert len(tree.seq_blocks) == 1
    assert tree.seq_blocks[0].func == Top.update_ff
    assert tree.seq_blocks[0].id == "[seq]update_ff"
    assert tree.seq_blocks[0].kind == Behavior.Kind.SEQ_BLOCK
    assert tree.seq_blocks[0].deps.reads == set()
    assert tree.seq_blocks[0].deps.writes == set()

    # TODO More tests for inheritance
    # - MRO
    # - None-Module base class
    # - Conflicts
    # - Override a builder?


def test_AssembleSR_after_assemble():
    class Top(RawModule):
        PARAM = ModuleParam(8)

        @build
        def build_all(self):
            self.a = Logic(8)
            self.b = Logic(8)

    top = Top()
    AssembleSR()(top)
    with pytest.raises(SRAssemblyError, match=r"Cannot overwrite parameter"):
        top.PARAM = 0
    with pytest.raises(SRAssemblyError, match=r"Cannot overwrite circuit"):
        top.a = 1


def _check_error(top: RawModule | Package, error: str):
    with pytest.raises(SRAssemblyError, match=error):
        AssembleSR()(top)


def test_AssembleSR_errors():
    # Rebuild top
    class Rebuild(RawModule):
        @build
        def build_all(self):
            ...

    top = Rebuild()
    AssembleSR()(top)
    _check_error(top, r"has already been assembled")

    # Reassign
    class Reassign(RawModule):
        @build
        def construct(self):
            self.child = CircuitObject()
            self.child = CircuitObject()

    # Also checks the builder name in the error string.
    _check_error(Reassign(), r"construct.*\n.*\n.*overwrite attribute 'child'")

    # Reassign in another builder
    class ReassignBuilder(RawModule):
        @build
        def build_child(self):
            self.child = CircuitObject()

        @build
        def reassign(self):
            self.child = CircuitObject()

    _check_error(ReassignBuilder(), r"overwrite attribute 'child'")

    # Reassign non-circuit
    class ReassignNotCircuit(RawModule):
        @build
        def build_all(self):
            self.child = CircuitObject()
            self.child = 1

    _check_error(ReassignNotCircuit(), r"overwrite attribute 'child'")

    # Call another builder
    class CallBuilder(RawModule):
        @build
        def build_child(self):
            self.child = CircuitObject()

        @build
        def build_all(self):
            self.build_child()

    _check_error(CallBuilder(), r"overwrite attribute 'child'")

    # Overwrite a function
    class OverwriteFunc(RawModule):
        @build
        def build_all(self):
            self.assemble = Logic()

    _check_error(OverwriteFunc(), r"overwrite callable attribute 'assemble'")

    # Rebuild a child
    class RebuildChild(RawModule):
        def __init__(self, out_obj: CircuitObject):
            super().__init__()
            self.out_obj = out_obj

        @build
        def build_all(self):
            self.child = self.out_obj

    obj = CircuitObject(name="out_obj")
    AssembleSR()(obj)
    _check_error(RebuildChild(out_obj=obj), r"has already been assembled")

    # Alias across builders
    class Alias(RawModule):
        @build
        def build_all(self):
            self.child = CircuitObject()

        @build
        def alias(self):
            self.child1 = self.child

    _check_error(Alias(), r"has already been assembled")


def test_AssembleSR_param_errors():
    # LocalParam overwrites ModuleParam
    class OverwriteMP(RawModule):
        PARAM = ModuleParam(8)

        @build
        def build_all(self):
            self.PARAM = LocalParam(8)

    _check_error(OverwriteMP(), r"Cannot overwrite module parameter")

    # Signal overwrites ModuleParam
    class OverwriteSignalMP(RawModule):
        PARAM = ModuleParam(8)

        @build
        def build_all(self):
            self.PARAM = Logic(8).output()

    _check_error(OverwriteSignalMP(), r"Cannot overwrite module parameter")

    # Bad data type
    class BadTypeLP(RawModule):
        @build
        def build_all(self):
            self.PARAM = LocalParam(8.0)

    _check_error(BadTypeLP(), r"Invalid value type 'float' for LocalParam")

    # Signal as LocalParam value
    class SignalLP(RawModule):
        @build
        def build_all(self):
            self.in_ = Logic(8)
            self.PARAM = LocalParam(self.in_)

    _check_error(SignalLP(), r"Invalid value type 'Logic' for LocalParam")

    # ParamConst
    class ParamConstLP(RawModule):
        @build
        def build_all(self):
            self.PARAM = ParamConst(8)

    _check_error(ParamConstLP(), r"Cannot create ParamConst attributes")

    # Not constant expression
    class NotConstLP(RawModule):
        @build
        def build_all(self):
            self.in_ = Logic(8)
            self.WIDTH = LocalParam(8)
            self.N = self.WIDTH + self.in_

    _check_error(NotConstLP(), r"LocalParam requires a constant expression")


def test_AssembleSR_submodule_errors():
    class SubReassign(RawModule):
        @build
        def build_sub(self):
            self.child = CircuitObject()
            self.child = CircuitObject()

    class Top(RawModule):
        @build
        def build_all(self):
            self.sub = SubReassign()

    # Check builder position
    _check_error(Top(), r"in build_sub\(\)")


# Print all error messages by replacing _check_error
#
def _print_assembly_error(top: RawModule | Package, error: str):
    try:
        AssembleSR()(top)
    except SRAssemblyError as e:
        print(e)


def print_AssembleSR_errors():
    global _check_error
    orig_check_error = _check_error
    _check_error = _print_assembly_error
    test_AssembleSR_errors()
    test_AssembleSR_param_errors()
    test_AssembleSR_submodule_errors()
    _check_error = orig_check_error
