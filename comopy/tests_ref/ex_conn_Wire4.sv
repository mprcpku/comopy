`timescale 1ns / 1ps

module Wire4(
  input  a,
         b,
         c,
  output w,
         x,
         y,
         z
);

  // Variables for output ports
  logic __w;
  logic __x;
  logic __y;
  logic __z;

  // @build connect()
  assign __w = a;
  assign __x = b;
  assign __y = b;
  assign __z = c;

  assign w = __w;
  assign x = __x;
  assign y = __y;
  assign z = __z;
endmodule
