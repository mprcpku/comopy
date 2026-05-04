`timescale 1ns / 1ps

module Popcount255(
  input  [254:0] in_,
  output [7:0]   out
);

  // Variables for output ports
  logic [7:0] __out;

  // @comb update()
  always_comb begin
    __out = 8'h0;
    for (logic [31:0] i = 0; i < 255; i += 1) begin
      __out = __out + {7'h0, in_[i]};
    end
  end // always_comb

  assign out = __out;
endmodule
