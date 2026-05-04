`timescale 1ns / 1ps

module Dff8r_raw(
  input        clk,
               reset,
  input  [7:0] d,
  output [7:0] q
);

  // Variables for output ports
  logic [7:0] __q;

  // @seq update_ff()
  always @(posedge clk) begin
    if (reset)
      __q <= 8'h0;
    else
      __q <= d;
  end // always @(posedge)

  assign q = __q;
endmodule
