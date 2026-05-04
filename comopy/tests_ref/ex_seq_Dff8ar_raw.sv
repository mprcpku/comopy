`timescale 1ns / 1ps

module Dff8ar_raw(
  input        clk,
               areset,
  input  [7:0] d,
  output [7:0] q
);

  // Variables for output ports
  logic [7:0] __q;

  // @seq update_ff()
  always @(posedge clk or posedge areset) begin
    if (areset)
      __q <= 8'h0;
    else
      __q <= d;
  end // always @(posedge, posedge)

  assign q = __q;
endmodule
