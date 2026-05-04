`timescale 1ns / 1ps

module Alwaysblock1(
  input  a,
         b,
  output out_assign,
         out_alwaysblock
);

  // Variables for output ports
  logic __out_assign;
  logic __out_alwaysblock;

  // @build build_all()
  assign __out_assign = a & b;

  // @comb update()
  always_comb
    __out_alwaysblock = a & b;

  assign out_assign = __out_assign;
  assign out_alwaysblock = __out_alwaysblock;
endmodule
