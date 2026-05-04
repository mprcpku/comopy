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

  // @comb update()
  always_comb begin
    __w = a;
    __x = b;
    __y = b;
    __z = c;
  end // always_comb

  assign w = __w;
  assign x = __x;
  assign y = __y;
  assign z = __z;
endmodule
