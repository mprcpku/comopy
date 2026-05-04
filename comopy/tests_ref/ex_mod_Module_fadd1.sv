`timescale 1ns / 1ps

module Module_fadd1(
  input  a,
         b,
         cin,
  output sum,
         cout
);

  // Variables for output ports
  logic __sum;
  logic __cout;

  // @build build_all()
  assign __sum = a ^ b ^ cin;
  assign __cout = a & b | a & cin | b & cin;

  assign sum = __sum;
  assign cout = __cout;
endmodule
