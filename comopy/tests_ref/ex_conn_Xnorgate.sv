`timescale 1ns / 1ps

module Xnorgate(
  input  a,
         b,
  output out
);

  // Variables for output ports
  logic __out;

  // @build connect()
  assign __out = ~(a ^ b);

  assign out = __out;
endmodule
