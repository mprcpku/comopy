`timescale 1ns / 1ps

module Dff8p_raw(
  input        clk,
               reset,
  input  [7:0] d,
  output [7:0] q
);

  // Variables for output ports
  logic [7:0] __q;

  // @seq update_ff()
  always @(negedge clk) begin
    if (reset)
      __q <= 8'h34;
    else
      __q <= d;
  end // always @(negedge)

  assign q = __q;
endmodule
