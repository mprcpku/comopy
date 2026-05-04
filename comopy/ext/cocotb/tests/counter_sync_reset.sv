// 4-bit counter with synchronous reset for cocotb integration testing.

`timescale 1ns / 1ps

module CounterSyncReset (
    input  logic       clk,
    input  logic       rst_n,
    input  logic       enable,
    output logic [3:0] count,
    output logic       skipped
);

    assign skipped = rst_n & !enable;

    always_ff @(posedge clk) begin
        if (!rst_n)
            count <= 4'b0000;
        else if (enable)
            count <= count + 1;
    end

endmodule
