`timescale 1ns / 1ps

module Wire1(
  input  in_,
  output out
);

  // Variables for output ports
  logic __out;

  // @build connect()
  assign __out = in_;

  assign out = __out;
endmodule
