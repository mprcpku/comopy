`timescale 1ns / 1ps

module Always_if2(
  input  cpu_overheated,
  output shut_off_computer,
  input  arrived,
         gas_tank_empty,
  output keep_driving
);

  // Variables for output ports
  logic __shut_off_computer;
  logic __keep_driving;

  // @comb computer()
  always_comb begin
    if (cpu_overheated)
      __shut_off_computer = 1'h1;
    else
      __shut_off_computer = 1'h0;
  end // always_comb

  // @comb car()
  always_comb begin
    if (~arrived)
      __keep_driving = ~gas_tank_empty;
    else
      __keep_driving = 1'h0;
  end // always_comb

  assign shut_off_computer = __shut_off_computer;
  assign keep_driving = __keep_driving;
endmodule
