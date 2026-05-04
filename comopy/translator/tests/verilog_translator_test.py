# Tests for VerilogTranslator
#

import comopy.testcases.ex_HDLBits_no_conn as ex
from comopy import IRStage, JobPipeline, SRStage
from comopy.ir.circt_ir import ir_to_raw_str, ir_to_str
from comopy.translator.verilog_translator import VerilogTranslator


def test_VerilogTranslator_emit():
    sv_top = (
        "`timescale 1ns / 1ps\n"
        "\n"
        "module Wire1(\n"
        "  input  in_,\n"
        "  output out\n"
        ");\n"
        "\n"
        "  // Variables for output ports\n"
        "  logic __out;\n"
        "\n"
        "  // @comb update()\n"
        "  always_comb\n"
        "    __out = in_;\n"
        "\n"
        "  assign out = __out;\n"
        "endmodule\n"
    )

    top = ex.Wire1()
    tree = SRStage()(top)
    tree_ir = IRStage()(tree)
    trans = VerilogTranslator(tree_ir)

    sv = trans.emit()
    assert sv == sv_top


def test_VerilogTranslator_debug(project_path):
    module = ex.Wire1()
    pipeline = JobPipeline(SRStage(), IRStage())
    tree_ir = pipeline(module)
    sv = VerilogTranslator(tree_ir).emit()

    filename = f"{project_path}/comopy/tests_out/TranslateVerilog_test"
    with open(f"{filename}.mlir", "w") as f:
        f.write(ir_to_str(tree_ir.ir_top))

    with open(f"{filename}.raw.mlir", "w") as f:
        f.write(ir_to_raw_str(tree_ir.ir_top))

    with open(f"{filename}.sv", "w") as f:
        f.write(sv)
        f.write("\n")
