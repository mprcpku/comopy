`timescale 1ns / 1ps

module Gates4(
  input  [3:0] in_,
  output       out_and,
               out_or,
               out_xor
);

  // Variables for output ports
  logic __out_and;
  logic __out_or;
  logic __out_xor;

  // @comb update()
  always_comb begin
    __out_and = &in_;
    __out_or = |in_;
    __out_xor = ^in_;
  end // always_comb

  assign out_and = __out_and;
  assign out_or = __out_or;
  assign out_xor = __out_xor;
endmodule
