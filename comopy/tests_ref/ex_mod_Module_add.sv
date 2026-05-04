`timescale 1ns / 1ps

module add16(
  input  [15:0] a,
                b,
  input         cin,
  output [15:0] sum,
  output        cout
);

  // Variables for output ports
  logic [15:0] __sum;
  logic        __cout;

  // @build build_all()
  assign {__cout, __sum} = {1'h0, a} + {1'h0, b} + {16'h0, cin};

  assign sum = __sum;
  assign cout = __cout;
endmodule

module Module_add(
  input  [31:0] a,
                b,
  output [31:0] sum
);

  // Variables for output ports
  logic [31:0] __sum;

  // add16 lo
  // s.lo = add16(s.a[:16], s.b[:16], 0, s.sum[:16])
  logic        __lo__cout;
  add16 lo (
    .a    (a[15:0]),
    .b    (b[15:0]),
    .cin  (1'h0),
    .sum  (__sum[0 +: 16]),
    .cout (__lo__cout)
  );

  // add16 hi
  // s.hi = add16(s.a[16:], s.b[16:], s.lo.cout, s.sum[16:])
  logic        __hi__cout;
  add16 hi (
    .a    (a[31:16]),
    .b    (b[31:16]),
    .cin  (__lo__cout),
    .sum  (__sum[16 +: 16]),
    .cout (__hi__cout)
  );

  assign sum = __sum;
endmodule
