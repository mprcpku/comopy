`timescale 1ns / 1ps

module Vector3(
  input  [4:0] a,
               b,
               c,
               d,
               e,
               f,
  output [7:0] w,
               x,
               y,
               z
);

  // Variables for output ports
  logic [7:0] __w;
  logic [7:0] __x;
  logic [7:0] __y;
  logic [7:0] __z;

  // @comb update()
  always_comb begin
    {__w, __x, __y, __z} = {a, b, c, d, e, f, 2'h3};
  end // always_comb

  assign w = __w;
  assign x = __x;
  assign y = __y;
  assign z = __z;
endmodule
