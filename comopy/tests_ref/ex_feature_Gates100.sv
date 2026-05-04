`timescale 1ns / 1ps

module Gates100(
  input  [99:0] in_,
  output        out_and,
                out_or,
                out_xor
);

  // Variables for output ports
  logic __out_and;
  logic __out_or;
  logic __out_xor;

  // @build build_all()
  assign __out_and = in_ == {100{1'h1}};
  assign __out_or = |in_;
  assign __out_xor = ^in_;

  assign out_and = __out_and;
  assign out_or = __out_or;
  assign out_xor = __out_xor;
endmodule
