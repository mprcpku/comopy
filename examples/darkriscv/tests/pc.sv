`timescale 1ns / 1ps

module PC(
  input         clk,
                xreset,
                halt,
                jreq,
  input  [31:0] jval,
  output [31:0] pc,
                next_pc
);

  // Variables for output ports
  logic      [31:0] __pc;
  logic      [31:0] __next_pc;

  // Local parameters
  localparam [31:0] RESET_PC = 0;

  // @seq update_pc()
  always @(posedge clk) begin
    if (xreset) begin
      __next_pc <= RESET_PC;
      __pc <= RESET_PC;
    end
    else begin
      __next_pc <= halt ? __next_pc : jreq ? jval : __next_pc + 32'h4;
      __pc <= halt ? __pc : __next_pc;
    end
  end // always @(posedge)

  assign pc = __pc;
  assign next_pc = __next_pc;
endmodule
