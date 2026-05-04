`timescale 1ns / 1ps

module Xnorgate(
  input  a,
         b,
  output out
);

  // Variables for output ports
  logic __out;

  // @comb update()
  always_comb
    __out = ~(a ^ b);

  assign out = __out;
endmodule
