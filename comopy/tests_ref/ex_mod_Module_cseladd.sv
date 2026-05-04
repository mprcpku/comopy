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

module Module_cseladd(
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

  // add16 hi0
  // s.hi0 = add16(s.a[16:], s.b[16:], 0)
  logic [15:0] __hi0__sum;
  logic        __hi0__cout;
  add16 hi0 (
    .a    (a[31:16]),
    .b    (b[31:16]),
    .cin  (1'h0),
    .sum  (__hi0__sum),
    .cout (__hi0__cout)
  );

  // add16 hi1
  // s.hi1 = add16(s.a[16:], s.b[16:], 1)
  logic [15:0] __hi1__sum;
  logic        __hi1__cout;
  add16 hi1 (
    .a    (a[31:16]),
    .b    (b[31:16]),
    .cin  (1'h1),
    .sum  (__hi1__sum),
    .cout (__hi1__cout)
  );

  // @build build_all()
  assign __sum[31:16] = __lo__cout ? __hi1__sum : __hi0__sum;

  assign sum = __sum;
endmodule
