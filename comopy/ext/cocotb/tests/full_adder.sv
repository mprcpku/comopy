// 4-bit full adder for cocotb integration testing.
//
//   {cout, sum} = a + b + cin

`timescale 1ns / 1ps

module FullAdder (
    input  logic [3:0] a,
    input  logic [3:0] b,
    input  logic       cin,
    output logic [3:0] sum,
    output logic       cout
);

    logic [4:0] result;
    assign result = {1'b0, a} + {1'b0, b} + {4'b0, cin};
    assign sum    = result[3:0];
    assign cout   = result[4];

endmodule
