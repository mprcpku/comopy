# ComoPy: Co-modeling tools for hardware generation with Python
#
# Copyright (C) 2024-2026 Microprocessor R&D Center (MPRC), Peking University
# SPDX-License-Identifier: MIT
#
# Author: Chun Yang

"""
Base class for all SPYRE modules.
"""

from __future__ import annotations

import inspect
from itertools import chain
from typing import Any, Callable

import circt.ir as IR
from circt.dialects import hw

from comopy.bitvals import Bits, ParamConst
from comopy.utils import FuncCodeInfo, SRAssemblyError

from .circuit_object import CircuitObject
from .connectable import Connectable
from .parameter import LocalParam, ModuleParam
from .signal import Input, Wire
from .tagged_class import TaggedClass, tagged_method

# Internal builder for module port connections
_spyre_internal_builder = "_connect_submodule_port"


# Decorators for tagged methods
#
def build(method: Callable) -> Callable:
    """Module methods that construct the circuit components."""
    return tagged_method(method, "build")


def check(method: Callable) -> Callable:
    """Module methods that validate constraints after assembly.

    WARNING: Checker methods must not create or modify any circuit elements.
    """
    return tagged_method(method, "check")


def comb(method: Callable) -> Callable:
    """Module methods that describe combinational logic."""
    return tagged_method(method, "comb")


def seq(method: Callable) -> Callable:
    """Module methods that describe sequential flip-flop logic."""
    return tagged_method(method, "seq")


class RawModule(TaggedClass, CircuitObject):
    """Base class for all SPYRE modules."""

    # Class attributes
    _tags: tuple[str, ...] = ("build", "check", "comb", "seq")
    _auto_pos_edges: tuple[str, ...] = ()
    _auto_neg_edges: tuple[str, ...] = ()
    _auto_ports: tuple[str, ...] = ()
    _func_info: dict[str, FuncCodeInfo] = {}

    # Class initialization
    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        # Create caches for each subclass.
        cls._func_info = {}

    # Class methods
    #
    @classmethod
    def get_builders(cls) -> tuple[Callable, ...]:
        """Get all tagged builder methods."""
        return cls.get_tagged_methods("build")

    @classmethod
    def get_builder_names(cls) -> list[str]:
        """Get method names of all builders for searching stack frame."""
        return [f.__name__ for f in cls.get_builders()]

    @classmethod
    def get_checkers(cls) -> tuple[Callable, ...]:
        """Get all tagged checker methods."""
        return cls.get_tagged_methods("check")

    @classmethod
    def get_comb_blocks(cls) -> tuple[Callable, ...]:
        """Get all tagged combinational block methods."""
        return cls.get_tagged_methods("comb")

    @classmethod
    def get_seq_blocks(cls) -> tuple[Callable, ...]:
        """Get all tagged sequential block methods."""
        return cls.get_tagged_methods("seq")

    @classmethod
    def load_func_info(cls, func: Callable) -> FuncCodeInfo:
        """Load and cache code information for a function."""
        assert callable(func)
        id = func.__qualname__
        info = cls._func_info.get(id, None)
        if not info:
            info = FuncCodeInfo(func)
            info.parse_ast()
            cls._func_info[id] = info
        return info

    @classmethod
    def get_func_info_by_name(cls, name: str) -> FuncCodeInfo | None:
        """Get code information of a function."""
        return cls._func_info.get(name, None)

    @classmethod
    def get_builder_frame_info(
        cls, frame: inspect.FrameInfo
    ) -> FuncCodeInfo | None:
        """Get function information of a stack frame."""
        # Check current bound builder first.
        func_name = frame.function
        func_filename = frame.filename
        func_lineno = frame.frame.f_code.co_firstlineno
        builder = getattr(cls, func_name, None)
        assert callable(builder)
        info = cls.load_func_info(builder)
        if info.file_path == func_filename and info.lineno == func_lineno:
            return info

        # Search all builders in MRO.
        # Cannot get the qualified name of a frame function in Python <3.11.
        # Python 3.11 introduces 'frame.f_code.co_qualname'.
        builder = None
        for func in reversed(cls.get_mro_tagged_methods("build")):
            if func.__name__ != func_name:
                continue
            cached = cls._func_info.get(func.__qualname__, None)
            if cached:
                filename = cached.file_path
                lineno = cached.lineno
            else:
                file = inspect.getsourcefile(func)
                assert file
                filename = file
                _, lineno = inspect.getsourcelines(func)
            if filename == func_filename and lineno == func_lineno:
                builder = func
                break

        if builder is None:
            return None
        assert callable(builder)
        return cls.load_func_info(builder)

    # Instance attributes
    _params: dict[str, ModuleParam]
    _param_conns: dict[str, Any]
    _ports: list[CircuitObject]
    _port_conns: list[Any]  # Signal | auto port name, avoid circular import
    _ir: hw.HWModuleOp
    _ir_type_map: dict[IR.Type, ParamConst]
    _simulator: Any  # Simulator instance
    _translator: Any  # Translator instance
    _vsimulator: Any  # Verilator-based simulator instance

    # Instance initialization
    def __init__(self, *args, **kwargs) -> None:
        TaggedClass.__init__(self)
        CircuitObject.__init__(self)
        self._params = {}
        self._param_conns = {}
        self._ports = []
        self._port_conns = []
        self._ir = None
        self._ir_type_map = {}
        self._simulator = None
        self._translator = None
        self._vsimulator = None
        self.__collect_params()

    def __collect_params(self) -> None:
        assert not self._params and not self._param_conns
        for name, param in vars(self.__class__).items():
            if not isinstance(param, ParamConst):
                continue

            # Check the parameter type.
            if isinstance(param, LocalParam):
                raise TypeError(
                    "LocalParam cannot be used as a class attribute."
                    "\n- Use ModuleParam for module parameters."
                )
            if type(param) is ParamConst:
                if param.is_expr:
                    # This can be supported in the future.
                    # It requires evaluating the expression with instantiated
                    # module parameters.
                    raise ValueError(
                        "Cannot create a module parameter with an expression."
                    )
                raise TypeError(
                    "ParamConst cannot be used as a class attribute."
                    "\n- Use ModuleParam for module parameters."
                )
            assert isinstance(param, ModuleParam)

            # Check parameter name conflicts.
            if param.param_name and param.param_name != name:
                raise ValueError(
                    f"Module parameter '{name}' cannot be an alias of "
                    f"another module parameter."
                )

            # Check and update a module parameter with parameterized width.
            value = param.param_value
            if isinstance(value, Bits) and value.is_parameterized:
                assert not param.is_expr
                # Check the default value.
                if value != 0:
                    raise ValueError(
                        f"Parameterized module parameter '{name}' "
                        "does not support a default value."
                    )
                # Update the parameterized width with instantiated parameters.
                width_param = value.width_param
                assert isinstance(width_param, ParamConst)
                if width_param.param_name:
                    inst_width_param = self.get_instance_param(
                        width_param.param_name
                    )
                    param._param_value = Bits(inst_width_param, 0)
                else:
                    assert width_param.is_expr
                    # Update the expression value.
                    inst_width = self.eval_param_expr(width_param)
                    width_param._param_value = inst_width
                    param._param_value = Bits(width_param, 0)

            # Register the parameter.
            param.param_name = name
            self._params[name] = param

            # Set the module parameter value for this instance.
            if name in self._kwargs:
                value = self._kwargs.pop(name)
                inst_param = param.instantiate(value)
                self._param_conns[name] = value
                setattr(self, name, inst_param)
            else:
                value = param.param_value
                if isinstance(value, Bits) and value.is_parameterized:
                    raise ValueError(
                        f"Parameterized module parameter '{name}' "
                        "requires a value at instantiation."
                    )
                setattr(self, name, ModuleParam(value, name))

    # CircuitObject
    #
    @property
    def is_module(self) -> bool:
        return True

    # Properties
    #
    @property
    def param_names(self) -> list[str]:
        return list(self._params.keys())

    @property
    def param_conns(self) -> dict[str, Any]:
        return self._param_conns

    @property
    def all_ports(self) -> list[CircuitObject]:
        assert self.assembled
        return self._ports

    @property
    def port_conns(self) -> list[Any]:
        assert self.assembled
        return self._port_conns

    @property
    def ir(self) -> hw.HWModuleOp:
        return self._ir

    @property
    def simulator(self) -> Any:
        return self._simulator

    @property
    def translator(self) -> Any:
        return self._translator

    @property
    def vsimulator(self) -> Any:
        return self._vsimulator

    # Module parameters
    #
    def get_module_param(self, name: str) -> ModuleParam:
        assert name in self._params
        param = self._params.get(name, None)
        assert isinstance(param, ModuleParam)
        return param

    def get_instance_param(self, name: str) -> ModuleParam:
        assert name in self._params
        param = getattr(self, name)
        assert isinstance(param, ModuleParam)
        return param

    def eval_param_expr(self, param: ParamConst) -> Any:
        leaves = param.all_overridable_leaves()
        leaf_values = {
            name: self.get_instance_param(name).param_value for name in leaves
        }
        return param.evaluate_with(leaf_values)

    # IR type mapping
    #
    def register_ir_type(
        self, ir_type: IR.Type, width_param: ParamConst
    ) -> None:
        assert isinstance(ir_type, IR.Type)
        assert isinstance(width_param, ParamConst)
        assert not width_param.is_literal
        if ir_type in self._ir_type_map:
            saved_width_param = self._ir_type_map[ir_type]
            assert isinstance(saved_width_param, ParamConst)
            # Only checks the value of the width parameter.
            # Checking for identical parameter expressions is not supported.
            # Use CIRCT IR for stricter checks, which supports parameter
            # expression canonicalization.
            assert saved_width_param == width_param
        self._ir_type_map[ir_type] = width_param

    def query_ir_type(self, ir_type: IR.Type) -> ParamConst:
        assert isinstance(ir_type, IR.Type)
        assert ir_type in self._ir_type_map
        width_param = self._ir_type_map[ir_type]
        assert isinstance(width_param, ParamConst)
        return width_param

    # Tool attachments
    #
    def attach_ir(self, ir) -> None:
        assert isinstance(ir, hw.HWModuleOp)
        assert self._ir is None
        self._ir = ir

    def attach_simulator(self, simulator) -> None:
        from comopy.simulator.base_simulator import BaseSimulator

        assert isinstance(simulator, BaseSimulator)
        assert self._simulator is None
        self._simulator = simulator

    def attach_translator(self, translator) -> None:
        from comopy.translator.base_translator import BaseTranslator

        assert isinstance(translator, BaseTranslator)
        assert self._translator is None
        self._translator = translator

    def attach_vsimulator(self, vsimulator) -> None:
        from comopy.verilator.vsimulator import VSimulator

        assert isinstance(vsimulator, VSimulator)
        assert self._vsimulator is None
        self._vsimulator = vsimulator

    # Assembling
    #
    def assemble(self) -> None:
        """Assemble the module by invoking all builder methods."""
        self.init_tagged_methods()
        self.__check_method_name_conflicts()
        self.__check_auto_port_name_conflicts()
        self.__build_auto_ports()
        builders = self.get_tagged_methods("build")
        for func in builders:
            func(self)
        self.__collect_ports()

    def __check_method_name_conflicts(self) -> None:
        # Instantiate a RawModule to collect all class/instance attributes.
        tmp_module = RawModule()
        raw_module_names = set(dir(tmp_module))
        tagged_names = set()
        for tag in self._tags:
            for method in self.get_tagged_methods(tag):
                tagged_names.add(method.__name__)
        conflicts = raw_module_names & tagged_names
        if conflicts:
            cls_name = self.__class__.__name__
            conflict_names = ", ".join(sorted(conflicts))
            raise NameError(
                f"Tagged methods in {cls_name} cannot override "
                f"RawModule names: {conflict_names}"
            )

    def __check_auto_port_name_conflicts(self) -> None:
        auto_pos_edges = set(self._auto_pos_edges)
        auto_neg_edges = set(self._auto_neg_edges)
        auto_ports = set(self._auto_ports)
        dup_names = auto_neg_edges & auto_pos_edges
        dup_names |= auto_ports & auto_pos_edges
        dup_names |= auto_ports & auto_neg_edges
        if dup_names:
            cls_name = self.__class__.__name__
            names = ", ".join(sorted(dup_names))
            raise NameError(
                f"Duplicated auto port names in module {cls_name}: {names}"
            )

    def __build_auto_ports(self) -> None:
        for name in self._auto_pos_edges:
            self.__setattr__(name, Input())
        for name in self._auto_neg_edges:
            self.__setattr__(name, Input())
        for name in self._auto_ports:
            self.__setattr__(name, Input())

    def __collect_ports(self) -> None:
        assert not self._ports
        assert not self._port_conns
        cls = self.__class__.__name__
        members = vars(self).values()
        self._ports = [
            p for p in members if isinstance(p, CircuitObject) and p.is_port
        ]
        port_names = [p.name for p in self._ports]
        n_ports = len(self._ports)
        conns = [None] * n_ports

        # Connect ports by order
        n_auto_ports = len(self._auto_pos_edges) + len(self._auto_neg_edges)
        n_auto_ports += len(self._auto_ports)
        if self._args:
            n = n_ports - n_auto_ports
            if len(self._args) > n:
                raise ValueError(
                    f"{cls}() expects {n} port arguments, "
                    f"got {len(self._args)}."
                )
            for i, arg in enumerate(self._args):
                # Check it in @= operator later.
                conns[i + n_auto_ports] = arg

        # Connect ports by name
        for name, conn in self._kwargs.items():
            if name not in port_names:
                raise ValueError(f"Invalid port name '{name}' in {cls}().")
            if self._args:
                raise ValueError(
                    f"{cls}() cannot mix ordered and named port connections."
                )
            idx = port_names.index(name)
            # Check it in @= operator later.
            conns[idx] = conn
        self._port_conns = conns

    # Submodule connection
    #
    def connect_submodule(self, submodule: RawModule) -> None:
        assert getattr(self, submodule.name, None) is submodule

        # Connect auto ports
        all_auto_ports = chain(
            self._auto_pos_edges, self._auto_neg_edges, self._auto_ports
        )
        for port_name in all_auto_ports:
            port = getattr(self, port_name, None)
            assert isinstance(port, Wire) and port.is_scalar_input
            submodule.__connect_auto_port(port)

        # Connect submodule ports
        for i, conn in enumerate(submodule._port_conns):
            if conn is None:
                continue
            port = submodule._ports[i]
            assert isinstance(port, CircuitObject)
            if port.is_input_port:
                self._connect_submodule_port(port, conn)
            elif port.is_output_port:
                if not isinstance(conn, Connectable):
                    raise TypeError(
                        f"Cannot connect output port '{port.name}' "
                        f"to '{type(conn).__name__}' value."
                    )
                self._connect_submodule_port(conn, port)
            else:
                assert port.is_inout_port
                assert isinstance(conn, Connectable), "UNIMPLEMENTED"
                # FIXME Only support in-out IOStruct
                self._connect_submodule_port(port, conn)
                self._connect_submodule_port(conn, port)

    def __connect_auto_port(self, port: Wire) -> None:
        port_name = port.name
        if not (
            port_name in self._auto_pos_edges
            or port_name in self._auto_neg_edges
            or port_name in self._auto_ports
        ):
            return
        for i, p in enumerate(self._ports):
            if p.name == port_name:
                assert isinstance(p, Wire) and p.is_scalar_input
                if self._port_conns[i] is not None:
                    raise SRAssemblyError(
                        f"Port '{port_name}' has been auto-connected."
                    )
                self._port_conns[i] = port
                break

    # Internal builder for module port connections
    # `_spyre_internal_builder` saves the name of this builder function.
    def _connect_submodule_port(self, dst, src) -> None:
        dst @= src

    # Post-assembly checks
    #
    def check_constraints(self) -> None:
        """Check module constraints after assembly."""
        checkers = self.get_tagged_methods("check")
        for func in checkers:
            func(self)
