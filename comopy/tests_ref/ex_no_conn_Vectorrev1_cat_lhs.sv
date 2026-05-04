`timescale 1ns / 1ps

module Vectorrev1_cat_lhs(
  input  [7:0] in_,
  output [7:0] out
);

  // Variables for output ports
  logic [7:0] __out;

  // @comb update()
  always_comb begin
    {__out[0], __out[1], __out[2], __out[3], __out[4], __out[5], __out[6], __out[7]} = in_;
  end // always_comb

  assign out = __out;
endmodule
