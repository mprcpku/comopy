`timescale 1ns / 1ps

module Vector4(
  input  [7:0]  in_,
  output [31:0] out
);

  // Variables for output ports
  logic [31:0] __out;

  // @comb update()
  always_comb
    __out = {{24{in_[7]}}, in_};

  assign out = __out;
endmodule
