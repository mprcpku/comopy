`timescale 1ns / 1ps

module Notgate(
  input  in_,
  output out
);

  // Variables for output ports
  logic __out;

  // @comb update()
  always_comb
    __out = ~in_;

  assign out = __out;
endmodule
