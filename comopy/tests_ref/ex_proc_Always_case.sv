`timescale 1ns / 1ps

module Always_case(
  input  [2:0] sel,
  input  [3:0] data0,
               data1,
               data2,
               data3,
               data4,
               data5,
  output [3:0] out
);

  // Variables for output ports
  logic [3:0] __out;

  // @comb update()
  always_comb begin
    unique case (sel)
      3'b000:
        __out = data0;
      3'b001:
        __out = data1;
      3'b010:
        __out = data2;
      3'b011:
        __out = data3;
      3'b100:
        __out = data4;
      3'b101:
        __out = data5;
      default:
        __out = 4'h0;
    endcase
  end // always_comb

  assign out = __out;
endmodule
