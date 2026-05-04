`timescale 1ns / 1ps

module mod_a2(
  output out1,
         out2,
  input  in1,
         in2,
         in3,
         in4
);

  // Variables for output ports
  logic __out1;
  logic __out2;

  // @build build_all()
  assign __out1 = in1 & in2;
  assign __out2 = in3 | in4;

  assign out1 = __out1;
  assign out2 = __out2;
endmodule

module Module_pos(
  input  a,
         b,
         c,
         d,
  output out1,
         out2
);

  // Variables for output ports
  logic __out1;
  logic __out2;

  // mod_a2 inst
  // s.inst = mod_a2(s.out1, s.out2, s.a, s.b, s.c, s.d)
  mod_a2 inst (
    .out1 (__out1),
    .out2 (__out2),
    .in1  (a),
    .in2  (b),
    .in3  (c),
    .in4  (d)
  );

  assign out1 = __out1;
  assign out2 = __out2;
endmodule
