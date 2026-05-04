`timescale 1ns / 1ps

module Reduction(
  input  [7:0] in_,
  output       parity
);

  // Variables for output ports
  logic __parity;

  // @build build_all()
  assign __parity = ^in_;

  assign parity = __parity;
endmodule
