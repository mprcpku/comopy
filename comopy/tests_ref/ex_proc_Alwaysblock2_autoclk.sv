`timescale 1ns / 1ps

module Alwaysblock2_autoclk(
  input  clk,
         a,
         b,
  output out_assign,
         out_always_comb,
         out_always_ff
);

  // Variables for output ports
  logic __out_assign;
  logic __out_always_comb;
  logic __out_always_ff;

  // @build build_all()
  assign __out_assign = a ^ b;

  // @comb update()
  always_comb
    __out_always_comb = a ^ b;

  // @seq update_ff()
  always @(posedge clk)
    __out_always_ff <= a ^ b;

  assign out_assign = __out_assign;
  assign out_always_comb = __out_always_comb;
  assign out_always_ff = __out_always_ff;
endmodule
