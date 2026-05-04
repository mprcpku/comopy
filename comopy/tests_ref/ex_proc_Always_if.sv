`timescale 1ns / 1ps

module Always_if(
  input  a,
         b,
         sel_b1,
         sel_b2,
  output out_assign,
         out_always
);

  // Variables for output ports
  logic __out_assign;
  logic __out_always;

  // @build assign()
  assign __out_assign = sel_b1 & sel_b2 ? b : a;

  // @comb update()
  always_comb begin
    if (sel_b1 & sel_b2)
      __out_always = b;
    else
      __out_always = a;
  end // always_comb

  assign out_assign = __out_assign;
  assign out_always = __out_always;
endmodule
