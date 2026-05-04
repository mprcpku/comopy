`timescale 1ns / 1ps

module my_dff8(
  input        clk,
  input  [7:0] d,
  output [7:0] q
);

  // Variables for output ports
  logic [7:0] __q;

  // @seq update_ff()
  always @(posedge clk)
    __q <= d;

  assign q = __q;
endmodule

module Module_shift8(
  input        clk,
  input  [7:0] d,
  input  [1:0] sel,
  output [7:0] q
);

  // Variables for output ports
  logic [7:0] __q;

  // my_dff8 dff0
  // s.dff0 = my_dff8(s.d)
  logic [7:0] __dff0__q;
  my_dff8 dff0 (
    .clk (clk),
    .d   (d),
    .q   (__dff0__q)
  );

  // my_dff8 dff1
  // s.dff1 = my_dff8(s.dff0.q)
  logic [7:0] __dff1__q;
  my_dff8 dff1 (
    .clk (clk),
    .d   (__dff0__q),
    .q   (__dff1__q)
  );

  // my_dff8 dff2
  // s.dff2 = my_dff8(s.dff1.q)
  logic [7:0] __dff2__q;
  my_dff8 dff2 (
    .clk (clk),
    .d   (__dff1__q),
    .q   (__dff2__q)
  );

  // @comb update()
  always_comb begin
    unique case (sel)
      2'b00:
        __q = d;
      2'b01:
        __q = __dff0__q;
      2'b10:
        __q = __dff1__q;
      2'b11:
        __q = __dff2__q;
    endcase
  end // always_comb

  assign q = __q;
endmodule
