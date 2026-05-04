`timescale 1ns / 1ps

module Vector100r(
  input  [99:0] in_,
  output [99:0] out
);

  // Variables for output ports
  logic [99:0] __out;

  // @comb update()
  always_comb begin
    for (logic [31:0] i = 0; i < 100; i += 1) begin
      __out[i] = in_[100 - i - 1];
    end
  end // always_comb

  assign out = __out;
endmodule
