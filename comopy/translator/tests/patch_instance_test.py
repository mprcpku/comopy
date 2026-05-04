# Tests for patching module instance
#

import pytest

from comopy import *
from comopy.bits import Bits, b16


# Enable all debugging configurations
@pytest.fixture(scope="module", autouse=True)
def with_comopy_context():
    with comopy_context(trans_config=TranslatorConfig.debug()):
        yield


# Test patching module parameters with parameterized widths.
class TestParamWidthMP(BaseTestCase):
    class ParamWidthMPfromBits(RawModule):
        class Sub(RawModule):
            WIDTH = ModuleParam(8)
            MASK = ModuleParam(Bits(WIDTH))
            VALUE = ModuleParam(Bits(WIDTH))

            @build
            def build_all(s):
                s.data_in = Input(s.WIDTH)
                s.data_out = Output(s.WIDTH)
                s.data_out @= s.data_in & s.MASK + s.VALUE

        DW = ModuleParam(16)

        @build
        def build_all(s):
            s.in_ = Input(s.DW)
            s.out = Output(s.DW)
            s.sub = s.Sub(
                s.in_, s.out, WIDTH=s.DW, MASK=b16(0xFF), VALUE=b16(0x01)
            )

    SV_mp_from_bits = (
        "module ParamWidthMPfromBits\n"
        "  #(parameter DW = 16) (\n"
        "  input  [DW - 1:0] in_,\n"
        "  output [DW - 1:0] out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic [DW - 1:0] __out;\n"
        "\n"
        "  // Sub sub\n"
        '  // @patch-seg-begin {"id":"_Unknown_::Sub_sub",'
        '"reason":"Submodule"}\n'
        '  // @patch-seg-end {"id":"_Unknown_::Sub_sub",'
        '"reason":"Submodule"}\n'
        "  Sub #(\n"
        "    .WIDTH(DW),\n"
        "    .MASK(16'hFF),\n"
        "    .VALUE(16'h1)\n"
        "  ) sub (\n"
        "    .data_in  (in_),\n"
        "    .data_out (__out)\n"
        "  );\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    def test_param_width_mp_from_bits(self):
        self.translate(self.ParamWidthMPfromBits(), self.SV_mp_from_bits)
