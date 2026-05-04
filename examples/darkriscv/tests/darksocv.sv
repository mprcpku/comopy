`timescale 1ns / 1ps

module Decoder(
  input         xreset,
                flush,
  input  [31:0] insn,
  output        lui,
                auipc,
                jal,
                jalr,
                bcc,
                lcc,
                scc,
                mcc,
                rcc,
                ccc,
  output [4:0]  rd_ptr,
                rs1_ptr,
                rs2_ptr,
  output [6:0]  opcode,
  output [2:0]  fct3,
  output [6:0]  fct7
);

  // Variables for output ports
  logic             __lui;
  logic             __auipc;
  logic             __jal;
  logic             __jalr;
  logic             __bcc;
  logic             __lcc;
  logic             __scc;
  logic             __mcc;
  logic             __rcc;
  logic             __ccc;
  logic      [4:0]  __rd_ptr;
  logic      [4:0]  __rs1_ptr;
  logic      [4:0]  __rs2_ptr;
  logic      [6:0]  __opcode;
  logic      [2:0]  __fct3;
  logic      [6:0]  __fct7;

  // Local parameters
  localparam [6:0]  LUI = 55;
  localparam [6:0]  AUIPC = 23;
  localparam [6:0]  JAL = 111;
  localparam [6:0]  JALR = 103;
  localparam [6:0]  BCC = 99;
  localparam [6:0]  LCC = 3;
  localparam [6:0]  SCC = 35;
  localparam [6:0]  MCC = 19;
  localparam [6:0]  RCC = 51;
  localparam [6:0]  CCC = 115;

  logic             invalid;
  logic      [31:0] insn_data;

  // @build assign_control()
  assign invalid = flush | xreset;
  assign __lui = invalid ? 1'h0 : insn[6:0] == LUI;
  assign __auipc = invalid ? 1'h0 : insn[6:0] == AUIPC;
  assign __jal = invalid ? 1'h0 : insn[6:0] == JAL;
  assign __jalr = invalid ? 1'h0 : insn[6:0] == JALR;
  assign __bcc = invalid ? 1'h0 : insn[6:0] == BCC;
  assign __lcc = invalid ? 1'h0 : insn[6:0] == LCC;
  assign __scc = invalid ? 1'h0 : insn[6:0] == SCC;
  assign __mcc = invalid ? 1'h0 : insn[6:0] == MCC;
  assign __rcc = invalid ? 1'h0 : insn[6:0] == RCC;
  assign __ccc = invalid ? 1'h0 : insn[6:0] == CCC;

  // @build assign_fields()
  assign insn_data = xreset ? 32'h0 : insn;
  assign __rd_ptr = xreset ? 5'h0 : insn_data[11:7];
  assign __rs1_ptr = insn_data[19:15];
  assign __rs2_ptr = insn_data[24:20];
  assign __opcode = flush ? 7'h0 : insn_data[6:0];
  assign __fct3 = insn_data[14:12];
  assign __fct7 = insn_data[31:25];

  assign lui = __lui;
  assign auipc = __auipc;
  assign jal = __jal;
  assign jalr = __jalr;
  assign bcc = __bcc;
  assign lcc = __lcc;
  assign scc = __scc;
  assign mcc = __mcc;
  assign rcc = __rcc;
  assign ccc = __ccc;
  assign rd_ptr = __rd_ptr;
  assign rs1_ptr = __rs1_ptr;
  assign rs2_ptr = __rs2_ptr;
  assign opcode = __opcode;
  assign fct3 = __fct3;
  assign fct7 = __fct7;
endmodule

module Immediate(
  input         xreset,
  input  [31:0] insn,
  output [31:0] simm,
                uimm
);

  // Variables for output ports
  logic      [31:0] __simm;
  logic      [31:0] __uimm;

  // Local parameters
  localparam [6:0]  SCC = 35;
  localparam [6:0]  BCC = 99;
  localparam [6:0]  JAL = 111;
  localparam [6:0]  LUI = 55;
  localparam [6:0]  AUIPC = 23;

  logic      [31:0] simm_i;
  logic      [31:0] simm_s;
  logic      [31:0] simm_b;
  logic      [31:0] simm_j;
  logic      [31:0] simm_u;
  logic      [31:0] uimm_i;
  logic      [31:0] uimm_s;
  logic      [31:0] uimm_b;
  logic      [31:0] uimm_j;
  logic      [31:0] uimm_u;

  // @build signed_imm()
  assign simm_i = {{20{insn[31]}}, insn[31:20]};
  assign simm_s = {{20{insn[31]}}, insn[31:25], insn[11:7]};
  assign simm_b = {{19{insn[31]}}, insn[31], insn[7], insn[30:25], insn[11:8], 1'h0};
  assign simm_j = {{11{insn[31]}}, insn[31], insn[19:12], insn[20], insn[30:21], 1'h0};
  assign simm_u = {insn[31:12], 12'h0};
  assign __simm =
    xreset
      ? 32'h0
      : insn[6:0] == SCC
          ? simm_s
          : insn[6:0] == BCC
              ? simm_b
              : insn[6:0] == JAL
                  ? simm_j
                  : insn[6:0] == LUI | insn[6:0] == AUIPC ? simm_u : simm_i;

  // @build unsigned_imm()
  assign uimm_i = {20'h0, insn[31:20]};
  assign uimm_s = {20'h0, insn[31:25], insn[11:7]};
  assign uimm_b = {19'h0, insn[31], insn[7], insn[30:25], insn[11:8], 1'h0};
  assign uimm_j = {11'h0, insn[31], insn[19:12], insn[20], insn[30:21], 1'h0};
  assign uimm_u = {insn[31:12], 12'h0};
  assign __uimm =
    xreset
      ? 32'h0
      : insn[6:0] == SCC
          ? uimm_s
          : insn[6:0] == BCC
              ? uimm_b
              : insn[6:0] == JAL
                  ? uimm_j
                  : insn[6:0] == LUI | insn[6:0] == AUIPC ? uimm_u : uimm_i;

  assign simm = __simm;
  assign uimm = __uimm;
endmodule

module ALU(
  input         rcc,
  input  [2:0]  fct3,
  input  [6:0]  fct7,
  input  [31:0] rs1,
                s2_regx,
                u2_regx,
  output [31:0] result
);

  // Variables for output ports
  logic      [31:0] __result;

  // Local parameters
  localparam [2:0]  ADD = 0;
  localparam [2:0]  SLL = 1;
  localparam [2:0]  SLT = 2;
  localparam [2:0]  SLTU = 3;
  localparam [2:0]  XOR = 4;
  localparam [2:0]  SRX = 5;
  localparam [2:0]  OR = 6;

  logic      [31:0] d_add;
  logic      [31:0] d_sll;
  logic      [31:0] d_slt;
  logic      [31:0] d_sltu;
  logic      [31:0] d_xor;
  logic      [31:0] d_srx;
  logic      [31:0] d_or;
  logic      [31:0] d_and;

  // @build calculate()
  assign d_add = rcc & fct7[5] ? rs1 - s2_regx : rs1 + s2_regx;
  assign d_sll = rs1 << u2_regx[4:0];
  assign d_slt = {31'h0, $signed(rs1) < $signed(s2_regx)};
  assign d_sltu = {31'h0, rs1 < s2_regx};
  assign d_xor = rs1 ^ s2_regx;
  assign d_srx = fct7[5] ? $signed($signed(rs1) >>> u2_regx[4:0]) : rs1 >> u2_regx[4:0];
  assign d_or = rs1 | s2_regx;
  assign d_and = rs1 & s2_regx;
  assign __result =
    fct3 == ADD
      ? d_add
      : fct3 == SLL
          ? d_sll
          : fct3 == SLT
              ? d_slt
              : fct3 == SLTU
                  ? d_sltu
                  : fct3 == XOR ? d_xor : fct3 == SRX ? d_srx : fct3 == OR ? d_or : d_and;

  assign result = __result;
endmodule

module Branch(
  input  [2:0]  fct3,
  input  [31:0] rs1,
                rs2,
                simm,
                data_addr,
                pc,
  input         jal,
                jalr,
                bcc,
  output [31:0] pc_simm,
  output        jreq,
  output [31:0] jval
);

  // Variables for output ports
  logic      [31:0] __pc_simm;
  logic             __jreq;
  logic      [31:0] __jval;

  // Local parameters
  localparam [2:0]  GEU = 7;
  localparam [2:0]  LTU = 6;
  localparam [2:0]  GE = 5;
  localparam [2:0]  LT = 4;
  localparam [2:0]  NE = 1;
  localparam [2:0]  EQ = 0;

  logic             bmux;

  // @build assign()
  assign bmux =
    fct3 == GEU & rs1 >= rs2 | fct3 == LTU & rs1 < rs2 | fct3 == GE
    & $signed(rs1) >= $signed(rs2) | fct3 == LT & $signed(rs1) < $signed(rs2) | fct3 == NE
    & rs1 != rs2 | fct3 == EQ & rs1 == rs2;
  assign __pc_simm = pc + simm;
  assign __jreq = jal | jalr | bcc & bmux;
  assign __jval = jalr ? data_addr : __pc_simm;

  assign pc_simm = __pc_simm;
  assign jreq = __jreq;
  assign jval = __jval;
endmodule

module LSU(
  input  [2:0]  fct3,
  input  [31:0] data_addr,
                data_in,
                rs2_reg,
  output [31:0] ld_data,
                st_data,
  output [3:0]  byte_en
);

  // Variables for output ports
  logic [31:0] __ld_data;
  logic [31:0] __st_data;
  logic [3:0]  __byte_en;

  logic [31:0] ld_b;
  logic [31:0] ld_bu;
  logic [31:0] ld_h;
  logic [31:0] ld_hu;
  logic [31:0] ld_w;
  logic [31:0] st_b;
  logic [31:0] st_h;
  logic [31:0] st_w;
  logic [3:0]  be_b;
  logic [3:0]  be_h;
  logic [3:0]  be_w;

  // @build load_data()
  wire  [7:0]  _data_in_31to24 = data_in[31:24];
  wire  [7:0]  _data_in_23to16 = data_in[23:16];
  wire  [7:0]  _data_in_15to8 = data_in[15:8];
  wire  [7:0]  _data_in_7to0 = data_in[7:0];
  assign ld_b =
    (&(data_addr[1:0]))
      ? {{24{_data_in_31to24[7]}}, _data_in_31to24}
      : data_addr[1:0] == 2'h2
          ? {{24{_data_in_23to16[7]}}, _data_in_23to16}
          : data_addr[1:0] == 2'h1
              ? {{24{_data_in_15to8[7]}}, _data_in_15to8}
              : {{24{_data_in_7to0[7]}}, _data_in_7to0};
  assign ld_bu =
    (&(data_addr[1:0]))
      ? {24'h0, data_in[31:24]}
      : data_addr[1:0] == 2'h2
          ? {24'h0, data_in[23:16]}
          : data_addr[1:0] == 2'h1 ? {24'h0, data_in[15:8]} : {24'h0, data_in[7:0]};
  wire  [15:0] _data_in_31to16 = data_in[31:16];
  wire  [15:0] _data_in_15to0 = data_in[15:0];
  assign ld_h =
    (&(data_addr[1]))
      ? {{16{_data_in_31to16[15]}}, _data_in_31to16}
      : {{16{_data_in_15to0[15]}}, _data_in_15to0};
  assign ld_hu = (&(data_addr[1])) ? {16'h0, data_in[31:16]} : {16'h0, data_in[15:0]};
  assign ld_w = data_in;
  assign __ld_data =
    fct3 == 3'h0
      ? ld_b
      : fct3 == 3'h1 ? ld_h : fct3 == 3'h4 ? ld_bu : fct3 == 3'h5 ? ld_hu : ld_w;

  // @build store_data()
  assign st_b =
    (&(data_addr[1:0]))
      ? {rs2_reg[7:0], 24'h0}
      : data_addr[1:0] == 2'h2
          ? {8'h0, rs2_reg[7:0], 16'h0}
          : data_addr[1:0] == 2'h1 ? {16'h0, rs2_reg[7:0], 8'h0} : {24'h0, rs2_reg[7:0]};
  assign st_h = (&(data_addr[1])) ? {rs2_reg[15:0], 16'h0} : {16'h0, rs2_reg[15:0]};
  assign st_w = rs2_reg;
  assign __st_data = fct3 == 3'h0 ? st_b : fct3 == 3'h1 ? st_h : st_w;

  // @build byte_enable()
  assign be_b =
    (&(data_addr[1:0]))
      ? 4'h8
      : data_addr[1:0] == 2'h2 ? 4'h4 : data_addr[1:0] == 2'h1 ? 4'h2 : 4'h1;
  assign be_h = data_addr[1] ? 4'hC : 4'h3;
  assign be_w = 4'hF;
  assign __byte_en =
    fct3 == 3'h0 | fct3 == 3'h4 ? be_b : fct3 == 3'h1 | fct3 == 3'h5 ? be_h : be_w;

  assign ld_data = __ld_data;
  assign st_data = __st_data;
  assign byte_en = __byte_en;
endmodule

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

module DarkRiscv(
  input         clk,
                reset,
  input  [31:0] insn_data,
  output [31:0] insn_addr,
  input  [31:0] data_in,
  output [31:0] data_out,
                data_addr,
  output        write,
                read,
  output [3:0]  byte_en,
  output        idle,
  output [3:0]  debug
);

  // Variables for output ports
  logic [31:0] __insn_addr;
  logic [31:0] __data_out;
  logic [31:0] __data_addr;
  logic        __write;
  logic        __read;
  logic [3:0]  __byte_en;
  logic        __idle;
  logic [3:0]  __debug;

  logic        xreset;
  logic        flush;
  logic        dack;
  logic        halt;
  logic        halt2;
  logic [31:0] insn2;
  logic [31:0] insn;
  logic [31:0] pc;
  logic        jreq;
  logic [31:0] regs[0:31];
  logic [4:0]  rd_ptr;
  logic [4:0]  rs1_ptr;
  logic [4:0]  rs2_ptr;
  logic [31:0] rd_reg;
  logic [31:0] rd_data;
  logic [31:0] rs1_reg;
  logic [31:0] rs2_reg;

  // Decoder dec
  logic        __dec__lui;
  logic        __dec__auipc;
  logic        __dec__jal;
  logic        __dec__jalr;
  logic        __dec__bcc;
  logic        __dec__lcc;
  logic        __dec__scc;
  logic        __dec__mcc;
  logic        __dec__rcc;
  logic        __dec__ccc;
  logic [6:0]  __dec__opcode;
  logic [2:0]  __dec__fct3;
  logic [6:0]  __dec__fct7;
  Decoder dec (
    .xreset  (xreset),
    .flush   (flush),
    .insn    (insn),
    .lui     (__dec__lui),
    .auipc   (__dec__auipc),
    .jal     (__dec__jal),
    .jalr    (__dec__jalr),
    .bcc     (__dec__bcc),
    .lcc     (__dec__lcc),
    .scc     (__dec__scc),
    .mcc     (__dec__mcc),
    .rcc     (__dec__rcc),
    .ccc     (__dec__ccc),
    .rd_ptr  (rd_ptr),
    .rs1_ptr (rs1_ptr),
    .rs2_ptr (rs2_ptr),
    .opcode  (__dec__opcode),
    .fct3    (__dec__fct3),
    .fct7    (__dec__fct7)
  );

  logic [31:0] s2_regx;
  logic [31:0] u2_regx;

  // Immediate imm
  logic [31:0] __imm__simm;
  logic [31:0] __imm__uimm;
  Immediate imm (
    .xreset (xreset),
    .insn   (insn),
    .simm   (__imm__simm),
    .uimm   (__imm__uimm)
  );

  // ALU alu
  logic [31:0] __alu__result;
  ALU alu (
    .rcc     (__dec__rcc),
    .fct3    (__dec__fct3),
    .fct7    (__dec__fct7),
    .rs1     (rs1_reg),
    .s2_regx (s2_regx),
    .u2_regx (u2_regx),
    .result  (__alu__result)
  );

  // Branch branch
  logic [31:0] __branch__pc_simm;
  logic [31:0] __branch__jval;
  Branch branch (
    .fct3      (__dec__fct3),
    .rs1       (rs1_reg),
    .rs2       (rs2_reg),
    .simm      (__imm__simm),
    .data_addr (__data_addr),
    .pc        (pc),
    .jal       (__dec__jal),
    .jalr      (__dec__jalr),
    .bcc       (__dec__bcc),
    .pc_simm   (__branch__pc_simm),
    .jreq      (jreq),
    .jval      (__branch__jval)
  );

  // LSU lsu
  logic [31:0] __lsu__ld_data;
  LSU lsu (
    .fct3      (__dec__fct3),
    .data_addr (__data_addr),
    .data_in   (data_in),
    .rs2_reg   (rs2_reg),
    .ld_data   (__lsu__ld_data),
    .st_data   (__data_out),
    .byte_en   (__byte_en)
  );

  // PC pc_gen
  logic [31:0] __pc_gen__pc;
  logic [31:0] __pc_gen__next_pc;
  PC pc_gen (
    .clk     (clk),
    .xreset  (xreset),
    .halt    (halt),
    .jreq    (jreq),
    .jval    (__branch__jval),
    .pc      (__pc_gen__pc),
    .next_pc (__pc_gen__next_pc)
  );

  // @build states()
  assign insn = halt2 ? insn2 : insn_data;
  assign __idle = flush;

  // @build reg_file()
  assign rd_reg = regs[rd_ptr];
  assign rs1_reg = regs[rs1_ptr];
  assign rs2_reg = regs[rs2_ptr];


  // @build submodules()
  assign s2_regx = __dec__mcc ? __imm__simm : rs2_reg;
  assign u2_regx = __dec__mcc ? __imm__uimm : rs2_reg;
  assign __read = __dec__lcc;
  assign __write = __dec__scc;
  assign halt = __read & ~dack;
  assign __data_addr = rs1_reg + __imm__simm;
  assign rd_data =
    __dec__lcc
      ? __lsu__ld_data
      : __dec__auipc
          ? __branch__pc_simm
          : __dec__jal | __dec__jalr
              ? __insn_addr
              : __dec__lui
                  ? __imm__simm
                  : __dec__mcc | __dec__rcc ? __alu__result : rd_reg;
  assign pc = __pc_gen__pc;
  assign __insn_addr = __pc_gen__next_pc;
  assign __debug = {xreset, __idle, __dec__scc, __dec__lcc};


  // @seq update_states()
  always @(posedge clk) begin
    xreset <= reset;
    if (xreset)
      dack <= 1'h0;
    else
      dack <= dack ? 1'h0 : __read ? 1'h1 : 1'h0;
    if (halt ^ halt2)
      insn2 <= insn_data;
    halt2 <= halt;
    flush <= xreset ? 1'h1 : halt ? flush : jreq;
  end // always @(posedge)

  // @seq update_regs()
  always @(posedge clk) begin
    if (xreset) begin
      for (logic [31:0] i = 0; i < 32; i += 1) begin
        regs[i] <= 32'h0;
      end
    end
    else
      regs[rd_ptr] <= (xreset | (|rd_ptr)) == 1'h0 ? 32'h0 : halt ? rd_reg : rd_data;
  end // always @(posedge)

  assign insn_addr = __insn_addr;
  assign data_out = __data_out;
  assign data_addr = __data_addr;
  assign write = __write;
  assign read = __read;
  assign byte_en = __byte_en;
  assign idle = __idle;
  assign debug = __debug;
endmodule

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

module DarkSocv(
  input        clk,
               reset,
  output [3:0] debug
);

  // Variables for output ports
  logic [3:0]  __debug;

  logic [31:0] xaddr;
  logic [31:0] xdata_in;

  // DarkRiscv core
  logic [31:0] __core__insn_data;
  logic [31:0] __core__data_in;
  logic [31:0] __core__insn_addr;
  logic [31:0] __core__data_out;
  logic [31:0] __core__data_addr;
  logic        __core__write;
  logic        __core__read;
  logic [3:0]  __core__byte_en;
  logic        __core__idle;
  logic [3:0]  __core__debug;
  DarkRiscv core (
    .clk       (clk),
    .reset     (reset),
    .insn_data (__core__insn_data),
    .insn_addr (__core__insn_addr),
    .data_in   (__core__data_in),
    .data_out  (__core__data_out),
    .data_addr (__core__data_addr),
    .write     (__core__write),
    .read      (__core__read),
    .byte_en   (__core__byte_en),
    .idle      (__core__idle),
    .debug     (__core__debug)
  );

  // Memory memory
  logic [31:0] __memory__insn_data;
  logic [31:0] __memory__data_out;
  logic        __memory__halt;
  Memory memory (
    .clk       (clk),
    .reset     (reset),
    .insn_addr (__core__insn_addr),
    .data_addr (__core__data_addr),
    .data_in   (__core__data_out),
    .write     (__core__write),
    .read      (__core__read),
    .byte_en   (__core__byte_en),
    .mem_waddr (xaddr),
    .insn_data (__memory__insn_data),
    .data_out  (__memory__data_out),
    .halt      (__memory__halt)
  );

  // @build submodules()
  assign xdata_in = __memory__data_out;
  assign __core__insn_data = __memory__insn_data;
  assign __core__data_in = xdata_in;
  assign __debug = {1'h0, __core__debug[2:0]};

  assign debug = __debug;
endmodule
