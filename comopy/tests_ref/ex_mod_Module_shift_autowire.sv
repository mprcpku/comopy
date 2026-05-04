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

module Module_shift_autowire(
  input  clk,
         d,
  output q
);

  // Variables for output ports
  logic __q;

  // my_dff dff0
  // s.dff0 = my_dff(clk=s.clk, d=s.d)
  logic __dff0__q;
  my_dff dff0 (
    .clk (clk),
    .d   (d),
    .q   (__dff0__q)
  );

  // my_dff dff1
  // s.dff1 = my_dff(s.clk, s.dff0.q)
  logic __dff1__q;
  my_dff dff1 (
    .clk (clk),
    .d   (__dff0__q),
    .q   (__dff1__q)
  );

  // my_dff dff2
  // s.dff2 = my_dff(s.clk, s.dff1.q, s.q)
  my_dff dff2 (
    .clk (clk),
    .d   (__dff1__q),
    .q   (__q)
  );

  assign q = __q;
endmodule
