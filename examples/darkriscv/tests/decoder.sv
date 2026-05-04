`timescale 1ns / 1ps

module Decoder(
  input         xreset,
                flush,
  input  [31:0] insn,
  output        lui,
                auipc,
                jal,
                jalr,
                bcc,
                lcc,
                scc,
                mcc,
                rcc,
                ccc,
  output [4:0]  rd_ptr,
                rs1_ptr,
                rs2_ptr,
  output [6:0]  opcode,
  output [2:0]  fct3,
  output [6:0]  fct7
);

  // Variables for output ports
  logic             __lui;
  logic             __auipc;
  logic             __jal;
  logic             __jalr;
  logic             __bcc;
  logic             __lcc;
  logic             __scc;
  logic             __mcc;
  logic             __rcc;
  logic             __ccc;
  logic      [4:0]  __rd_ptr;
  logic      [4:0]  __rs1_ptr;
  logic      [4:0]  __rs2_ptr;
  logic      [6:0]  __opcode;
  logic      [2:0]  __fct3;
  logic      [6:0]  __fct7;

  // Local parameters
  localparam [6:0]  LUI = 55;
  localparam [6:0]  AUIPC = 23;
  localparam [6:0]  JAL = 111;
  localparam [6:0]  JALR = 103;
  localparam [6:0]  BCC = 99;
  localparam [6:0]  LCC = 3;
  localparam [6:0]  SCC = 35;
  localparam [6:0]  MCC = 19;
  localparam [6:0]  RCC = 51;
  localparam [6:0]  CCC = 115;

  logic             invalid;
  logic      [31:0] insn_data;

  // @build assign_control()
  assign invalid = flush | xreset;
  assign __lui = invalid ? 1'h0 : insn[6:0] == LUI;
  assign __auipc = invalid ? 1'h0 : insn[6:0] == AUIPC;
  assign __jal = invalid ? 1'h0 : insn[6:0] == JAL;
  assign __jalr = invalid ? 1'h0 : insn[6:0] == JALR;
  assign __bcc = invalid ? 1'h0 : insn[6:0] == BCC;
  assign __lcc = invalid ? 1'h0 : insn[6:0] == LCC;
  assign __scc = invalid ? 1'h0 : insn[6:0] == SCC;
  assign __mcc = invalid ? 1'h0 : insn[6:0] == MCC;
  assign __rcc = invalid ? 1'h0 : insn[6:0] == RCC;
  assign __ccc = invalid ? 1'h0 : insn[6:0] == CCC;

  // @build assign_fields()
  assign insn_data = xreset ? 32'h0 : insn;
  assign __rd_ptr = xreset ? 5'h0 : insn_data[11:7];
  assign __rs1_ptr = insn_data[19:15];
  assign __rs2_ptr = insn_data[24:20];
  assign __opcode = flush ? 7'h0 : insn_data[6:0];
  assign __fct3 = insn_data[14:12];
  assign __fct7 = insn_data[31:25];

  assign lui = __lui;
  assign auipc = __auipc;
  assign jal = __jal;
  assign jalr = __jalr;
  assign bcc = __bcc;
  assign lcc = __lcc;
  assign scc = __scc;
  assign mcc = __mcc;
  assign rcc = __rcc;
  assign ccc = __ccc;
  assign rd_ptr = __rd_ptr;
  assign rs1_ptr = __rs1_ptr;
  assign rs2_ptr = __rs2_ptr;
  assign opcode = __opcode;
  assign fct3 = __fct3;
  assign fct7 = __fct7;
endmodule
