`timescale 1ns / 1ps

module Vector5(
  input         a,
                b,
                c,
                d,
                e,
  output [24:0] out
);

  // Variables for output ports
  logic [24:0] __out;

  logic [24:0] top;
  logic [24:0] bottom;

  // @build connect()
  assign top = {{5{a}}, {5{b}}, {5{c}}, {5{d}}, {5{e}}};
  assign bottom = {5{a, b, c, d, e}};
  assign __out = ~top ^ bottom;

  assign out = __out;
endmodule
