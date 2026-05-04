`timescale 1ns / 1ps

module mod_a1(
  input  in1,
         in2,
  output out
);

  // Variables for output ports
  logic __out;

  // @build build_all()
  assign __out = in1 & in2;

  assign out = __out;
endmodule

module ModuleInst(
  input  a,
         b,
  output out
);

  // Variables for output ports
  logic __out;

  // mod_a1 inst
  // s.inst = mod_a1()
  logic __inst__in1;
  logic __inst__in2;
  logic __inst__out;
  mod_a1 inst (
    .in1 (__inst__in1),
    .in2 (__inst__in2),
    .out (__inst__out)
  );

  // @build build_all()
  assign __inst__in1 = a;
  assign __inst__in2 = b;
  assign __out = __inst__out;

  assign out = __out;
endmodule
