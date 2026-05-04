`timescale 1ns / 1ps

module my_dff(
  input  clk,
         d,
  output q
);

  // Variables for output ports
  logic __q;

  // @build build_all()
  assign __q = d;

  assign q = __q;
endmodule

module Module_shift(
  input  clk,
         d,
  output q
);

  // Variables for output ports
  logic __q;

  logic a;
  logic b;

  // my_dff dff0
  // s.dff0 = my_dff(s.clk, s.d, s.a)
  my_dff dff0 (
    .clk (clk),
    .d   (d),
    .q   (a)
  );

  // my_dff dff1
  // s.dff1 = my_dff(s.clk, s.a, s.b)
  my_dff dff1 (
    .clk (clk),
    .d   (a),
    .q   (b)
  );

  // my_dff dff2
  // s.dff2 = my_dff(s.clk, s.b, s.q)
  my_dff dff2 (
    .clk (clk),
    .d   (b),
    .q   (__q)
  );


  assign q = __q;
endmodule
