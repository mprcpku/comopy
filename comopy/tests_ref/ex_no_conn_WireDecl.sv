`timescale 1ns / 1ps

module WireDecl(
  input  a,
         b,
         c,
         d,
  output out,
         out_n
);

  // Variables for output ports
  logic __out;
  logic __out_n;

  logic w1;
  logic w2;

  // @comb update()
  always_comb begin
    w1 = a & b;
    w2 = c & d;
    __out = w1 | w2;
    __out_n = ~__out;
  end // always_comb

  assign out = __out;
  assign out_n = __out_n;
endmodule
