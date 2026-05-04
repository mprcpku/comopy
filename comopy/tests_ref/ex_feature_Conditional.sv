`timescale 1ns / 1ps

module Conditional(
  input  [7:0] a,
               b,
               c,
               d,
  output [7:0] min
);

  // Variables for output ports
  logic [7:0] __min;

  logic [7:0] m1;
  logic [7:0] m2;

  // @build build_all()
  assign m1 = a < b ? a : b;
  assign m2 = c < d ? c : d;
  assign __min = m1 < m2 ? m1 : m2;

  assign min = __min;
endmodule
