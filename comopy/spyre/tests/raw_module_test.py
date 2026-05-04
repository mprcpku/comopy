# Tests for RawModule
#

import pytest

from comopy.bits import b4, b8
from comopy.bitvals import Bits, ParamConst
from comopy.spyre.assemble_sr import AssembleSR
from comopy.spyre.parameter import LocalParam, ModuleParam
from comopy.spyre.raw_module import RawModule, build, comb, seq
from comopy.spyre.signal import Input, Output
from comopy.utils import SRAssemblyError


def test_RawModule_func_info():
    class Sub(RawModule):
        ...

    class Top(RawModule):
        sub1 = Sub()
        sub2 = Sub()

    assert Top._func_info is not RawModule._func_info
    assert Sub._func_info is not RawModule._func_info
    assert Top._func_info is not Sub._func_info

    top = Top()
    assert top.get_func_info_by_name("update1") is None
    # cache info
    top._func_info["update1"] = 1
    top._func_info["update2"] = 2
    assert len(top._func_info) == 2
    assert top.get_func_info_by_name("update1") == 1
    assert top.get_func_info_by_name("update2") == 2
    # no cache entry
    assert top.get_func_info_by_name("update3") is None
    # update
    top._func_info["update1"] = 3
    assert len(top._func_info) == 2
    assert top.get_func_info_by_name("update1") == 3
    # no cache entry
    assert top.sub1.get_func_info_by_name("update") is None
    # cached in class, not in instance
    top.sub1._func_info["update"] = "sub1"
    assert len(top.sub1._func_info) == 1
    assert len(top.sub2._func_info) == 1
    assert top.sub1.get_func_info_by_name("update") == "sub1"
    assert top.sub2.get_func_info_by_name("update") == "sub1"
    top.sub2._func_info["update"] = "sub2"
    assert len(top.sub1._func_info) == 1
    assert len(top.sub2._func_info) == 1
    assert top.sub1.get_func_info_by_name("update") == "sub2"
    assert top.sub2.get_func_info_by_name("update") == "sub2"
    # cached in subclass, not in base class Module
    assert len(top._func_info) == 2

    class NewTop(Top):
        ...

    new_top = NewTop()
    assert new_top._func_info is not top._func_info
    assert new_top.get_func_info_by_name("update1") is None
    assert len(top._func_info) == 2
    assert len(new_top._func_info) == 0
    new_top._func_info["update1"] = 4
    assert top.get_func_info_by_name("update1") == 3
    assert new_top.get_func_info_by_name("update1") == 4


def test_RawModule_properties():
    module = RawModule()
    assert module.assembled is False
    assert module.simulating is False
    assert module.is_module is True
    assert module.is_package is False
    assert module.is_port is False
    assert module.ir is None
    assert module.simulator is None
    assert module.translator is None
    assert module.vsimulator is None


class Outer(RawModule):
    @build
    def build_all(s):  # pragma: no cover
        ...

    @comb
    def update(s):  # pragma: no cover
        ...

    @seq
    def update_ff(s):  # pragma: no cover
        ...


def test_RawModule_builders():
    assert Outer._tags == ("build", "check", "comb", "seq")
    assert Outer._tagged_methods == {}
    assert Outer._tagged_methods is not RawModule._tagged_methods
    assert Outer._bound_methods == {}
    assert Outer._bound_methods is not RawModule._bound_methods

    assert Outer.get_tagged_methods("build") == ()
    outer1 = Outer()
    outer2 = Outer()
    outer1.init_tagged_methods()
    assert Outer.get_builders() == (Outer.build_all,)
    assert outer1.get_builders() == (Outer.build_all,)
    assert outer2.get_builders() == (Outer.build_all,)
    outer2.init_tagged_methods()
    assert outer1.get_builders() == (Outer.build_all,)
    assert outer2.get_builders() == (Outer.build_all,)
    assert Outer.get_builder_names() == ["build_all"]

    class Common(Outer):
        @build
        def build_common(s):  # pragma: no cover
            ...

    class Inner(Common):
        @build
        def build_ports(s):  # pragma: no cover
            ...

        @build
        def build_connections(s):  # pragma: no cover
            ...

    assert Outer.get_builders() == (Outer.build_all,)
    assert Common.get_builders() == ()
    assert Inner.get_builders() == ()
    inner1 = Inner()
    inner2 = Inner()
    inner1.init_tagged_methods()
    assert inner1.get_builder_names() == [
        "build_all",
        "build_common",
        "build_ports",
        "build_connections",
    ]
    assert inner2.get_builder_names() == inner1.get_builder_names()
    inner2.init_tagged_methods()
    assert inner1.get_builder_names() == [
        "build_all",
        "build_common",
        "build_ports",
        "build_connections",
    ]
    assert inner2.get_builder_names() == inner1.get_builder_names()

    # No builder
    class NoBuilder(RawModule):
        ...

    assert NoBuilder.get_builders() == ()
    no_builder = NoBuilder()
    no_builder.init_tagged_methods()
    assert NoBuilder.get_builders() == ()
    assert no_builder.get_builder_names() == []


def test_RawModule_comb_blocks():
    outer = Outer()
    outer.init_tagged_methods()
    combs = outer.get_comb_blocks()
    assert combs == (Outer.update,)

    class Common(Outer):
        # override Outer.update()
        @comb
        def update(s):  # pragma: no cover
            ...

    class Inner(Common):
        @comb
        def update1(s):  # pragma: no cover
            ...

        @comb
        def update2(s):  # pragma: no cover
            ...

    # Not assembled
    assert Common.get_comb_blocks() == ()
    assert Inner.get_comb_blocks() == ()

    inner = Inner()
    assert not inner.assembled
    inner._assemble()
    assert inner.assembled
    assert Common.get_comb_blocks() == (Common.update,)
    assert Inner.get_comb_blocks() == (
        Common.update,
        Inner.update1,
        Inner.update2,
    )
    assert len(inner.get_comb_blocks()) == 3


def test_RawModule_seq_blocks():
    outer = Outer()
    outer.init_tagged_methods()
    seqs = outer.get_seq_blocks()
    assert seqs == (Outer.update_ff,)

    class Common(Outer):
        # override Outer.update_ff()
        @seq
        def update_ff(s):  # pragma: no cover
            ...

    class Inner(Common):
        @seq
        def update1_ff(s):  # pragma: no cover
            ...

        @seq
        def update2_ff(s):  # pragma: no cover
            ...

    # Not assembled
    assert Common.get_seq_blocks() == ()
    assert Inner.get_seq_blocks() == ()

    inner = Inner()
    assert not inner.assembled
    inner._assemble()
    assert inner.assembled
    assert Common.get_seq_blocks() == (Common.update_ff,)
    assert Inner.get_seq_blocks() == (
        Common.update_ff,
        Inner.update1_ff,
        Inner.update2_ff,
    )
    assert len(inner.get_seq_blocks()) == 3


def test_RawModule_submodule():
    class Sub(RawModule):
        @build
        def build_all(s):
            s.a = Input(8)
            s.b = Input(8)
            s.x = Output(8)
            s.x @= s.a ^ s.b

    # Connect all by order
    class AllOrdered(RawModule):
        @build
        def build_all(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.out = Output(8)
            s.sub = Sub(s.in1, s.in2, s.out)

    top = AllOrdered()
    tree = AssembleSR()(top)
    assert len(tree.inst_blocks) == 1
    assert tree.inst_blocks[0].id == "[inst]sub"
    assert len(tree.conn_blocks) == 3
    assert top.sub.port_conns == [top.in1, top.in2, top.out]

    # Connect partial by order
    class PartialOrdered(RawModule):
        @build
        def build_all(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.out = Output(8)
            s.sub = Sub(s.in1, s.in2)

    top = PartialOrdered()
    tree = AssembleSR()(top)
    assert len(tree.inst_blocks) == 1
    assert tree.inst_blocks[0].id == "[inst]sub"
    assert len(tree.conn_blocks) == 2
    assert top.sub.port_conns == [top.in1, top.in2, None]

    # Connect all by name
    class AllNamed(RawModule):
        @build
        def build_all(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.out = Output(8)
            s.sub = Sub(a=s.in1, b=s.in2, x=s.out)

    top = AllNamed()
    tree = AssembleSR()(top)
    assert len(tree.inst_blocks) == 1
    assert tree.inst_blocks[0].id == "[inst]sub"
    assert len(tree.conn_blocks) == 3
    assert top.sub.port_conns == [top.in1, top.in2, top.out]

    # Connect partial by name
    class PartialNamed(RawModule):
        @build
        def build_all(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.out = Output(8)
            s.sub = Sub(a=s.in1, x=s.out)

    top = PartialNamed()
    tree = AssembleSR()(top)
    assert len(tree.inst_blocks) == 1
    assert tree.inst_blocks[0].id == "[inst]sub"
    assert len(tree.conn_blocks) == 2
    assert top.sub.port_conns == [top.in1, None, top.out]


def test_RawModule_param():
    class Incr(RawModule):
        WIDTH = ModuleParam(8)
        STEP = ModuleParam(Bits(WIDTH))

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.out @= s.in_ + s.STEP

    class TopDefault(RawModule):
        @build
        def build_all(s):
            s.incr = Incr(WIDTH=4, STEP=b4(1))

    # Class parameters have not initialized yet.
    assert isinstance(Incr.WIDTH, ModuleParam)
    assert Incr.WIDTH.param_value == 8
    assert Incr.WIDTH.param_name == ""
    assert isinstance(Incr.STEP, ModuleParam)
    assert isinstance(Incr.STEP.param_value, Bits)
    assert Incr.STEP.param_value.width_param is Incr.WIDTH
    assert Incr.STEP.param_value == 0
    assert Incr.STEP.param_name == ""

    # Collect and initialize parameters in __init__().
    incr = Incr(STEP=b8(1))
    assert Incr.WIDTH.param_name == "WIDTH"  # updated during collection
    assert Incr.STEP.param_name == "STEP"  # updated during collection
    assert incr.param_names == ["WIDTH", "STEP"]
    assert isinstance(incr.WIDTH, ModuleParam)
    assert incr.WIDTH is not Incr.WIDTH
    assert incr.WIDTH.param_value == 8
    assert incr.WIDTH.param_name == "WIDTH"
    assert isinstance(incr.STEP, ModuleParam)
    assert isinstance(incr.STEP.param_value, Bits)
    assert incr.get_instance_param("STEP") is incr.STEP
    assert not incr.STEP.param_value.is_parameterized  # instance value
    assert incr.STEP.param_value == 1
    assert incr.STEP.param_name == "STEP"
    mp_step = incr.get_module_param("STEP")
    assert mp_step is Incr.STEP
    assert mp_step is not incr.STEP
    assert isinstance(mp_step, ModuleParam)
    assert isinstance(mp_step.param_value, Bits)
    assert mp_step.param_value.is_parameterized
    assert mp_step.param_value.width_param is incr.WIDTH
    assert mp_step.param_value == 0
    assert mp_step.param_name == "STEP"

    # Assemble the module
    top = TopDefault()
    AssembleSR()(top)
    assert Incr.WIDTH.param_value == 8
    assert Incr.WIDTH.param_name == "WIDTH"
    assert not Incr.WIDTH.is_expr
    assert Incr.STEP.param_value == 0
    assert Incr.STEP.param_name == "STEP"
    assert not Incr.STEP.is_expr
    assert top.incr.param_names == ["WIDTH", "STEP"]
    assert top.incr.get_module_param("WIDTH") is Incr.WIDTH
    assert top.incr.get_instance_param("WIDTH") is top.incr.WIDTH
    assert top.incr.get_module_param("STEP") is Incr.STEP
    assert top.incr.get_instance_param("STEP") is top.incr.STEP
    assert isinstance(top.incr.WIDTH, ModuleParam)
    assert top.incr.WIDTH.param_value == 4
    assert top.incr.WIDTH.param_name == "WIDTH"
    assert not top.incr.WIDTH.is_expr
    assert isinstance(top.incr.STEP, ModuleParam)
    assert isinstance(top.incr.STEP.param_value, Bits)
    assert not top.incr.STEP.param_value.is_parameterized  # instance value
    assert top.incr.STEP.param_value == 1
    assert top.incr.STEP.param_name == "STEP"
    assert not top.incr.STEP.is_expr
    assert top.incr.in_.nbits == 4
    assert top.incr.in_.is_parameterized
    assert top.incr.in_.width_param is top.incr.WIDTH
    assert top.incr.out.nbits == 4
    assert top.incr.out.is_parameterized
    assert top.incr.out.width_param is top.incr.WIDTH


def _check_error(top: RawModule, error: str):
    with pytest.raises(SRAssemblyError, match=error):
        AssembleSR()(top)


def test_RawModule_tagged_errors():
    # Conflict with reserved method names
    with pytest.raises(NameError, match=r"conflicts with a reserved name"):

        class ReservedMethod1(RawModule):
            @build
            def assemble(s):  # pragma: no cover
                ...

    with pytest.raises(NameError, match=r"conflicts with a reserved name"):

        class ReservedMethod2(RawModule):
            @comb
            def assemble_connection(s):  # pragma: no cover
                ...

    # Conflict with TaggedClass names
    with pytest.raises(NameError, match=r"conflicts with a TaggedClass attr"):

        class TaggedAttrName(RawModule):
            @seq
            def _tags(s):  # pragma: no cover
                ...

    with pytest.raises(NameError, match=r"conflicts with a TaggedClass attr"):

        class TaggedMethodName(RawModule):
            @build
            def init_tagged_methods(s):  # pragma: no cover
                ...

    # Class as builder
    class ClassBuilder(RawModule):
        @build
        class builder:
            def __call__():  # pragma: no cover
                ...

    _check_error(ClassBuilder(), r"Tagged .* is not a function.")

    # Re-define the module
    class Redefined(RawModule):
        @build
        def build_ports(s):  # pragma: no cover
            ...

    class Redefined(RawModule):  # noqa: F811
        @build
        def build_ports(s):  # pragma: no cover
            ...

    _check_error(Redefined(), r"Tagged .* is not current")

    # Re-define the module
    class Redefined(RawModule):
        @build
        def build_all(s):  # pragma: no cover
            ...

    _check_error(Redefined(), r"Tagged .* is not found")

    # Duplicate comb block
    class DupBlock(RawModule):
        @comb
        def update(s):  # pragma: no cover
            ...

        @comb
        def update(s):  # noqa: F811
            ...  # pragma: no cover

    _check_error(DupBlock(), r"Tagged .* is not current")

    # Conflict with RawModule names
    class PropertyName(RawModule):
        @build
        def all_ports(s):  # pragma: no cover
            ...

    _check_error(PropertyName(), r"PropertyName cannot override .* all_ports")

    class ClassAttr(RawModule):
        @build
        def _auto_ports(s):  # pragma: no cover
            ...

    _check_error(ClassAttr(), r"ClassAttr cannot override .* _auto_ports")

    class AttrName(RawModule):
        @comb
        def _simulator(s):  # pragma: no cover
            ...

    _check_error(AttrName(), r"AttrName cannot override .* _simulator")

    class ClassMethod(RawModule):
        @seq
        def get_comb_blocks(s):  # pragma: no cover
            ...

    _check_error(ClassMethod(), r"ClassMethod cannot .* get_comb_blocks")

    class MethodName(RawModule):
        @build
        def connect_submodule(s):  # pragma: no cover
            ...

    _check_error(MethodName(), r"MethodName cannot .* connect_submodule")

    class ConnBuilder(RawModule):
        @build
        def _connect_submodule_port(s):  # pragma: no cover
            ...

    _check_error(ConnBuilder(), r"ConnBuilder .* _connect_submodule_port")


def test_RawModule_auto_port_errors():
    class DupAutoPorts(RawModule):
        _auto_pos_edges = ("clk",)
        _auto_neg_edges = ("rst_n",)
        _auto_ports = ("enable", "clk", "rst_n")

    _check_error(DupAutoPorts(), r"Duplicated .* DupAutoPorts: clk, rst_n")


def test_RawModule_port_errors():
    class RedirectPort(RawModule):
        @build
        def build_all(s):
            s.in1 = Input(8)
            s.out = Output(8)
            s.in2 = Input(8).input()

    _check_error(RedirectPort(), r"Cannot change signal direction")


def test_RawModule_connect_errors():
    class Sub(RawModule):
        @build
        def build_all(s):
            s.a = Input(8)
            s.b = Input(8)
            s.x = Output(8)
            s.x @= s.a ^ s.b

    # More ports by order
    class TooManyArgs(RawModule):
        @build
        def build_all(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.out = Output(8)
            s.sub = Sub(s.in1, s.in2, s.out, s.out)

    _check_error(TooManyArgs(), r"Sub\(\) expects 3 port .* got 4")

    # Bad port name
    class BadPortName(RawModule):
        @build
        def build_all(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.out = Output(8)
            s.sub = Sub(a=s.in1, b=s.in2, y=s.out)

    _check_error(BadPortName(), r"Invalid port name 'y' in Sub\(\)")

    # Mixed ordered and named connections
    class MixedConns(RawModule):
        @build
        def build_all(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.out = Output(8)
            s.sub = Sub(s.in1, b=s.in2, x=s.out)

    _check_error(MixedConns(), r"Sub\(\) cannot mix ordered and named")

    # Output to int
    class OutputToInt(RawModule):
        @build
        def build_all(s):
            s.in1 = Input(8)
            s.in2 = Input(8)
            s.out = Output(8)
            s.sub = Sub(s.in1, s.in2, 0)

    _check_error(OutputToInt(), r"Cannot connect output port 'x' to 'int'")


def test_RawModule_param_errors():
    # LocalParam as module parameter
    class IncrLocalParamMP(RawModule):
        WIDTH = LocalParam(8)

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.out @= s.in_ + 1

    class LocalParamMP(RawModule):
        @build
        def build_all(s):
            s.incr = IncrLocalParamMP()

    _check_error(LocalParamMP(), r"LocalParam cannot .* class attribute")

    # ModuleParam expression
    class IncrModuleParamExpr(RawModule):
        WIDTH = ModuleParam(7) + 1

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.out @= s.in_ + 1

    class ModuleParamExpr(RawModule):
        @build
        def build_all(s):
            s.incr = IncrModuleParamExpr()

    _check_error(ModuleParamExpr(), r"Cannot create .* with an expression")

    # ParamConst expression
    class IncrParamConstExpr(RawModule):
        WIDTH = ParamConst(7) + 1

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.out @= s.in_ + 1

    class ParamConstExpr(RawModule):
        @build
        def build_all(s):
            s.incr = IncrParamConstExpr()

    _check_error(ParamConstExpr(), r"Cannot create .* with an expression")

    # ParamConst as module parameter
    class IncrParamConstMP(RawModule):
        WIDTH = ParamConst(8)

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.out @= s.in_ + 1

    class ParamConstMP(RawModule):
        @build
        def build_all(s):
            s.incr = IncrParamConstMP()

    _check_error(ParamConstMP(), r"ParamConst cannot .* class attribute")

    # Parameter alias
    class IncrParamAlias(RawModule):
        WIDTH = ModuleParam(8)
        W2 = WIDTH

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.out @= s.in_ + 1

    class ParamAlias(RawModule):
        @build
        def build_all(s):
            s.incr = IncrParamAlias()

    _check_error(ParamAlias(), r"cannot be an alias of another module param")

    # Default value for parameterized module parameter
    class GetParamWidthDefault(RawModule):
        WIDTH = ModuleParam(8)
        VALUE = ModuleParam(Bits(WIDTH, 1))

        @build
        def build_all(s):
            s.out = Output(s.WIDTH)
            s.out @= s.VALUE

    class ParamWidthDefValue(RawModule):
        @build
        def build_all(s):
            s.m = GetParamWidthDefault(VALUE=b8(1))

    _check_error(ParamWidthDefValue(), r"'VALUE' does not support a default")

    # No value for parameterized module parameter at instantiation
    class GetParamWidth(RawModule):
        WIDTH = ModuleParam(8)
        VALUE = ModuleParam(Bits(WIDTH))

        @build
        def build_all(s):
            s.out = Output(s.WIDTH)
            s.out @= s.VALUE

    class NoParamWidthValue(RawModule):
        @build
        def build_all(s):
            s.m = GetParamWidth()

    _check_error(NoParamWidthValue(), r"parameter 'VALUE' requires a value")

    # Mismatched type for int parameter
    class Incr(RawModule):
        WIDTH = ModuleParam(8)
        STEP = ModuleParam(b4(1))

        @build
        def build_all(s):
            s.in_ = Input(s.WIDTH)
            s.out = Output(s.WIDTH)
            s.out @= s.in_ + s.STEP.S.ext(s.WIDTH)

    class BadIntParam(RawModule):
        @build
        def build_all(s):
            s.incr = Incr(WIDTH=b4(8))

    _check_error(BadIntParam(), r"Invalid .* 'WIDTH', expected int")

    # Mismatched type for Bits parameter
    class BadBitsParam(RawModule):
        @build
        def build_all(s):
            s.incr = Incr(STEP=8)

    _check_error(BadBitsParam(), r"Invalid .* 'STEP', expected Bits4")

    # Mismatched width for Bits parameter
    class BadBitsWidth(RawModule):
        @build
        def build_all(s):
            s.incr = Incr(STEP=b8(8))

    _check_error(BadBitsWidth(), r"Invalid .* 'STEP', expected Bits4")

    # Mismatched width for Bits parameter from expression
    class BadBitsWidthExpr(RawModule):
        DEFAULT_STEP = ModuleParam(b8(1))

        @build
        def build_all(s):
            s.incr = Incr(STEP=s.DEFAULT_STEP + 1)

    _check_error(BadBitsWidthExpr(), r"Invalid .* 'STEP', expected Bits4")

    # Mismatched width for parameterized module parameter
    class BadParamWidthValue1(RawModule):
        @build
        def build_all(s):
            s.m = GetParamWidth(WIDTH=16, VALUE=b8(1))  # WIDTH changed

    _check_error(BadParamWidthValue1(), r"Invalid .* 'VALUE', expected Bits16")

    class BadParamWidthValue2(RawModule):
        @build
        def build_all(s):
            s.m = GetParamWidth(VALUE=b4(1))  # VALUE not matches WIDTH

    _check_error(BadParamWidthValue2(), r"Invalid .* 'VALUE', expected Bits8")

    # Bits literal with parameterized width
    class BitsParamWidth(RawModule):
        DW = ModuleParam(16)

        @build
        def build_all(s):
            s.m = GetParamWidth(WIDTH=s.DW, VALUE=Bits(s.DW, 1))

    _check_error(BitsParamWidth(), r"'VALUE' cannot .* a parameterized")


# Print all error messages by replacing _check_error
#
def _print_assembly_error(top: RawModule, error: str):
    try:
        AssembleSR()(top)
    except SRAssemblyError as e:
        print(e)


def print_RawModule_errors():
    global _check_error
    orig_check_error = _check_error
    _check_error = _print_assembly_error
    test_RawModule_tagged_errors()
    test_RawModule_auto_port_errors()
    test_RawModule_port_errors()
    test_RawModule_connect_errors()
    test_RawModule_param_errors()
    _check_error = orig_check_error
