`timescale 1ns / 1ps

module Dff16e_raw(
  input         clk,
                resetn,
  input  [1:0]  byteena,
  input  [15:0] d,
  output [15:0] q
);

  // Variables for output ports
  logic [15:0] __q;

  // @seq update_ff()
  always @(posedge clk) begin
    if (~resetn)
      __q <= 16'h0;
    else begin
      if (byteena[0]) begin
        __q[7:0] <= d[7:0];
      end
      if (byteena[1]) begin
        __q[15:8] <= d[15:8];
      end
    end
  end // always @(posedge)

  assign q = __q;
endmodule
