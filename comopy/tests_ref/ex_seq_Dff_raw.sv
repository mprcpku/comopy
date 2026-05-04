`timescale 1ns / 1ps

module Dff_raw(
  input  clk,
         d,
  output q
);

  // Variables for output ports
  logic __q;

  // @seq update_ff()
  always @(posedge clk)
    __q <= d;

  assign q = __q;
endmodule
