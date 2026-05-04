`timescale 1ns / 1ps

module MuxDff_raw(
  input  clk,
         L,
         r_in,
         q_in,
  output Q
);

  // Variables for output ports
  logic __Q;

  // @seq update_q()
  always @(posedge clk)
    __Q <= L ? r_in : q_in;

  assign Q = __Q;
endmodule
