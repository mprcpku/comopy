`timescale 1ns / 1ps

module Vector1(
  input  [15:0] in_,
  output [7:0]  out_hi,
                out_lo
);

  // Variables for output ports
  logic [7:0] __out_hi;
  logic [7:0] __out_lo;

  // @comb update()
  always_comb begin
    __out_hi = in_[15:8];
    __out_lo = in_[7:0];
  end // always_comb

  assign out_hi = __out_hi;
  assign out_lo = __out_lo;
endmodule
