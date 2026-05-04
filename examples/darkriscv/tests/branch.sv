`timescale 1ns / 1ps

module Branch(
  input  [2:0]  fct3,
  input  [31:0] rs1,
                rs2,
                simm,
                data_addr,
                pc,
  input         jal,
                jalr,
                bcc,
  output [31:0] pc_simm,
  output        jreq,
  output [31:0] jval
);

  // Variables for output ports
  logic      [31:0] __pc_simm;
  logic             __jreq;
  logic      [31:0] __jval;

  // Local parameters
  localparam [2:0]  GEU = 7;
  localparam [2:0]  LTU = 6;
  localparam [2:0]  GE = 5;
  localparam [2:0]  LT = 4;
  localparam [2:0]  NE = 1;
  localparam [2:0]  EQ = 0;

  logic             bmux;

  // @build assign()
  assign bmux =
    fct3 == GEU & rs1 >= rs2 | fct3 == LTU & rs1 < rs2 | fct3 == GE
    & $signed(rs1) >= $signed(rs2) | fct3 == LT & $signed(rs1) < $signed(rs2) | fct3 == NE
    & rs1 != rs2 | fct3 == EQ & rs1 == rs2;
  assign __pc_simm = pc + simm;
  assign __jreq = jal | jalr | bcc & bmux;
  assign __jval = jalr ? data_addr : __pc_simm;

  assign pc_simm = __pc_simm;
  assign jreq = __jreq;
  assign jval = __jval;
endmodule
