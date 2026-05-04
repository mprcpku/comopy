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

  // @build connect()
  assign w1 = a & b;
  assign w2 = c & d;
  assign __out = w1 | w2;
  assign __out_n = ~__out;

  assign out = __out;
  assign out_n = __out_n;
endmodule
