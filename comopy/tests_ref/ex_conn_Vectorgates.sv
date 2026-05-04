`timescale 1ns / 1ps

module Vectorgates(
  input  [2:0] a,
               b,
  output [2:0] out_or_bitwise,
  output       out_or_logical,
  output [5:0] out_not
);

  // Variables for output ports
  logic [2:0] __out_or_bitwise;
  logic       __out_or_logical;
  logic [5:0] __out_not;

  // @build connect()
  assign __out_or_bitwise = a | b;
  assign __out_or_logical = (|a) | (|b);
  assign __out_not[2:0] = ~a;
  assign __out_not[5:3] = ~b;

  assign out_or_bitwise = __out_or_bitwise;
  assign out_or_logical = __out_or_logical;
  assign out_not = __out_not;
endmodule
