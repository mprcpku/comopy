`timescale 1ns / 1ps

module Vector2(
  input  [31:0] in_,
  output [31:0] out
);

  // Variables for output ports
  logic [31:0] __out;

  // @build connect()
  assign __out[31:24] = in_[7:0];
  assign __out[23:16] = in_[15:8];
  assign __out[15:8] = in_[23:16];
  assign __out[7:0] = in_[31:24];

  assign out = __out;
endmodule
