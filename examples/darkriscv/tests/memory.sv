`timescale 1ns / 1ps

module Memory(
  input         clk,
                reset,
  input  [31:0] insn_addr,
                data_addr,
                data_in,
  input         write,
                read,
  input  [3:0]  byte_en,
  output [31:0] mem_waddr,
                insn_data,
                data_out,
  output        halt
);

  // Variables for output ports
  logic      [31:0] __mem_waddr;
  logic      [31:0] __insn_data;
  logic      [31:0] __data_out;
  logic             __halt;

  // Local parameters
  localparam [31:0] MLEN = 13;

  logic      [31:0] mem[0:2047];
  logic             d_ack;
  logic             d_hit;
  logic             w_hit;

  // @build data_bus()
  assign d_hit = ~(read & d_ack != 1'h1);
  assign w_hit = 1'h1;
  assign __halt = ~d_hit | ~w_hit;

  // @seq insn_bus()
  always @(posedge clk) begin
    __insn_data <= reset ? 32'h0 : mem[insn_addr[MLEN - 1 : 2]];
  end // always @(posedge)

  // @seq update_dack()
  always @(posedge clk)
    d_ack <= reset ? 1'h0 : read ? 1'h1 : 1'h0;

  // @seq read_data()
  always @(posedge clk) begin
    __data_out <= reset ? 32'h0 : mem[data_addr[MLEN - 1 : 2]];
  end // always @(posedge)

  // @seq write_data()
  always @(posedge clk) begin
    for (logic [31:0] i = 0; i < 4; i += 1) begin
      if (~__halt & write & data_addr[31] == 1'h0 & byte_en[i]) begin
        mem[data_addr[MLEN - 1 : 2]][i * 8 +: 8] <= data_in[i * 8 +: 8];
      end
    end
    __mem_waddr <= reset ? 32'h0 : data_addr;
  end // always @(posedge)

  assign mem_waddr = __mem_waddr;
  assign insn_data = __insn_data;
  assign data_out = __data_out;
  assign halt = __halt;
endmodule
