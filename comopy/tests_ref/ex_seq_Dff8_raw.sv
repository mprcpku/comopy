`timescale 1ns / 1ps

module Dff8_raw(
  input        clk,
  input  [7:0] d,
  output [7:0] q
);

  // Variables for output ports
  logic [7:0] __q;

  // @seq update_ff()
  always @(posedge clk)
    __q <= d;

  assign q = __q;
endmodule
