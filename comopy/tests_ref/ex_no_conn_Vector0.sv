`timescale 1ns / 1ps

module Vector0(
  input  [2:0] vec,
  output [2:0] outv,
  output       o0,
               o1,
               o2
);

  // Variables for output ports
  logic [2:0] __outv;
  logic       __o0;
  logic       __o1;
  logic       __o2;

  // @comb update()
  always_comb begin
    __outv = vec;
    __o0 = vec[0];
    __o1 = vec[1];
    __o2 = vec[2];
  end // always_comb

  assign outv = __outv;
  assign o0 = __o0;
  assign o1 = __o1;
  assign o2 = __o2;
endmodule
