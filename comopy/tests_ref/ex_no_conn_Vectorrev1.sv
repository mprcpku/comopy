`timescale 1ns / 1ps

module Vectorrev1(
  input  [7:0] in_,
  output [7:0] out
);

  // Variables for output ports
  logic [7:0] __out;

  // @comb update()
  always_comb
    __out = {in_[0], in_[1], in_[2], in_[3], in_[4], in_[5], in_[6], in_[7]};

  assign out = __out;
endmodule
