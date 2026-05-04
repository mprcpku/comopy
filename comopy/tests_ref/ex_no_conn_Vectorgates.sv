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

  // @comb update()
  always_comb begin
    __out_or_bitwise = a | b;
    __out_or_logical = (|a) | (|b);
    __out_not[2:0] = ~a;
    __out_not[5:3] = ~b;
  end // always_comb

  assign out_or_bitwise = __out_or_bitwise;
  assign out_or_logical = __out_or_logical;
  assign out_not = __out_not;
endmodule
