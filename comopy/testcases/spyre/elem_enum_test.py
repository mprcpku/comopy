# Tests for SPYRE structural element: enum
#

import pytest

from comopy import *


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(ir_config=IRConfig.debug()):
        yield


class State(EnumBase):
    IDLE = AUTO
    BUSY = AUTO
    DONE = AUTO


# Test enum assignment and expression.
class TestEnum(BaseTestCase):
    class IO(IOStruct):
        in_ = Input(2)
        out = Output(2)

    # Enum variables
    #
    class EnumVars(RawModule):
        @build
        def build_all(s):
            s.in_ = Input(2)
            s.out = Output(2)
            s.state1 = State()
            s.state2 = State()

            s.state1 @= State.IDLE if s.in_ == 0 else State.BUSY
            s.out @= s.state2

        @comb
        def update(s):
            if s.state1 == State.IDLE:
                s.state2 /= State.DONE
            else:
                if s.state1 != State.DONE:
                    s.state2 /= State.BUSY
                else:
                    s.state2 /= State.IDLE

    TV_vars = [IO(), (0, 2), (1, 1), (2, 1), (3, 1)]
    SV_vars = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef enum bit [1:0] "
        "{State_IDLE, State_BUSY, State_DONE} State;\n"
        "`endif // _TYPESCOPE_global\n"
        "module EnumVars(\n"
        "  input  [1:0] in_,\n"
        "  output [1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [1:0] __out;\n"
        "\n"
        "  State       state1;\n"
        "  State       state2;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign state1 = in_ == 2'h0 ? State_IDLE : State_BUSY;\n"
        "  assign __out = /*cast(bit[1:0])*/state2;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    if (state1 == State_IDLE)\n"
        "      state2 = State_DONE;\n"
        "    else if (~(state1 == State_DONE))\n"
        "      state2 = State_BUSY;\n"
        "    else\n"
        "      state2 = State_IDLE;\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_enum_vars(self):
        self.simulate(self.EnumVars(), self.TV_vars)
        self.translate(self.EnumVars(), self.SV_vars)

    # Enum ports
    #
    class EnumPorts(RawModule):
        @build
        def build_all(s):
            s.in_ = State().input()
            s.out = State().output()

        @comb
        def update(s):
            if s.in_ == State.IDLE:
                s.out /= State.BUSY
            elif s.in_ == State.BUSY:
                s.out /= State.DONE
            else:
                s.out /= State.IDLE

    TV_ports = [
        IO(),
        (State.IDLE, State.BUSY),
        (State.BUSY, State.DONE),
        (State.DONE, State.IDLE),
    ]
    SV_ports = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef enum bit [1:0] "
        "{State_IDLE, State_BUSY, State_DONE} State;\n"
        "`endif // _TYPESCOPE_global\n"
        "module EnumPorts(\n"
        "  input  State in_,\n"
        "  output State out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  State __out;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    if (in_ == State_IDLE)\n"
        "      __out = State_BUSY;\n"
        "    else if (in_ == State_BUSY)\n"
        "      __out = State_DONE;\n"
        "    else\n"
        "      __out = State_IDLE;\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_enum_ports(self):
        self.simulate(self.EnumPorts(), self.TV_ports)
        self.translate(self.EnumPorts(), self.SV_ports)

    # Enum port connections
    #
    class ConnectEnum(RawModule):
        class SubModule(RawModule):
            @build
            def build_all(s):
                s.state_in = State().input()
                s.state_out = State().output()
                s.state_out @= s.state_in

        @build
        def build_all(s):
            s.in_ = State().input()
            s.out = State().output()
            s.sub = s.SubModule(s.in_, s.out)

    TV_connect_enum = [
        IO(),
        (State.IDLE, State.IDLE),
        (State.BUSY, State.BUSY),
        (State.DONE, State.DONE),
    ]
    SV_connect_enum = (
        "module ConnectEnum(\n"
        "  input  State in_,\n"
        "  output State out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  State __out;\n"
        "\n"
        "  // SubModule sub\n"
        "  // s.sub = s.SubModule(s.in_, s.out)\n"
        "  SubModule sub (\n"
        "    .state_in  (in_),\n"
        "    .state_out (__out)\n"
        "  );\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_connect_enum(self):
        self.simulate(self.ConnectEnum(), self.TV_connect_enum)
        self.translate(self.ConnectEnum(), self.SV_connect_enum)

    # Enum port connections with auto variables
    #
    class ConnectEnumAuto(RawModule):
        class SubModule(RawModule):
            @build
            def build_all(s):
                s.state_in = State().input()
                s.state_out = State().output()
                s.state_out @= s.state_in

        @build
        def build_all(s):
            s.in_ = State().input()
            s.out = State().output()
            s.sub = s.SubModule()

            s.sub.state_in @= s.in_
            s.out @= s.sub.state_out

    SV_connect_enum_auto = (
        "module ConnectEnumAuto(\n"
        "  input  State in_,\n"
        "  output State out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  State __out;\n"
        "\n"
        "  // SubModule sub\n"
        "  // s.sub = s.SubModule()\n"
        "  State __sub__state_in;\n"
        "  State __sub__state_out;\n"
        "  SubModule sub (\n"
        "    .state_in  (__sub__state_in),\n"
        "    .state_out (__sub__state_out)\n"
        "  );\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __sub__state_in = in_;\n"
        "  assign __out = __sub__state_out;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_connect_enum_auto(self):
        self.simulate(self.ConnectEnumAuto(), self.TV_connect_enum)
        self.translate(self.ConnectEnumAuto(), self.SV_connect_enum_auto)


class Enum(EnumBase):
    A = AUTO
    B = AUTO
    C = AUTO
    D = AUTO


# Test enum in case statements.
class TestEnumCase(BaseTestCase):
    class IO(IOStruct):
        in_ = Input(2)
        out = Output(2)

    # No default case
    #
    class OneHot(RawModule):
        @build
        def build_all(s):
            s.in_ = Enum().input()
            s.out = Enum().output()
            s.out @= s.in_

            s.one_hot = Logic(4)

        @comb
        def update(s):
            match s.in_:
                case Enum.A:
                    s.one_hot /= 0b0001
                case Enum.B:
                    s.one_hot /= 0b0010
                case Enum.C:
                    s.one_hot /= 0b0100
                case Enum.D:
                    s.one_hot /= 0b1000

    TV_one_hot = [
        IO(),
        (Enum.A, Enum.A),
        (Enum.B, Enum.B),
        (Enum.C, Enum.C),
        (Enum.D, Enum.D),
    ]
    SV_one_hot = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef enum bit [1:0] {Enum_A, Enum_B, Enum_C, Enum_D} Enum;\n"
        "`endif // _TYPESCOPE_global\n"
        "module OneHot(\n"
        "  input  Enum in_,\n"
        "  output Enum out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  Enum        __out;\n"
        "\n"
        "  logic [3:0] one_hot;\n"
        "\n"
        "  // @build build_all()\n"
        "  assign __out = in_;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    unique case (in_)\n"
        "      Enum_A:\n"
        "        one_hot = 4'h1;\n"
        "      Enum_B:\n"
        "        one_hot = 4'h2;\n"
        "      Enum_C:\n"
        "        one_hot = 4'h4;\n"
        "      Enum_D:\n"
        "        one_hot = 4'h8;\n"
        "    endcase\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_enum_one_hot(self):
        self.simulate(self.OneHot(), self.TV_one_hot)
        self.translate(self.OneHot(), self.SV_one_hot)

    # Default case to cover all enum values
    #
    class NextState(RawModule):
        @build
        def build_all(s):
            s.in_ = State().input()
            s.out = State().output()

        @comb
        def update(s):
            match s.in_:
                case State.IDLE:
                    s.out /= State.BUSY
                case State.BUSY:
                    s.out /= State.DONE
                case State.DONE:
                    s.out /= State.IDLE
                case _:
                    s.out /= State.IDLE

    TV_next_state = [
        IO(),
        (State.IDLE, State.BUSY),
        (State.BUSY, State.DONE),
        (State.DONE, State.IDLE),
    ]
    SV_next_state = (
        "`ifndef _TYPESCOPE_global\n"
        "`define _TYPESCOPE_global\n"
        "  typedef enum bit [1:0] "
        "{State_IDLE, State_BUSY, State_DONE} State;\n"
        "`endif // _TYPESCOPE_global\n"
        "module NextState(\n"
        "  input  State in_,\n"
        "  output State out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  State __out;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb begin\n"
        "    unique case (in_)\n"
        "      State_IDLE:\n"
        "        __out = State_BUSY;\n"
        "      State_BUSY:\n"
        "        __out = State_DONE;\n"
        "      State_DONE:\n"
        "        __out = State_IDLE;\n"
        "      default:\n"
        "        __out = State_IDLE;\n"
        "    endcase\n"
        "  end // always_comb\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_next_state(self):
        self.simulate(self.NextState(), self.TV_next_state)
        self.translate(self.NextState(), self.SV_next_state)
