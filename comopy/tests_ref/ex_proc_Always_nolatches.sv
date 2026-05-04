`timescale 1ns / 1ps

module Always_nolatches(
  input  [15:0] scancode,
  output        left,
                down,
                right,
                up
);

  // Variables for output ports
  logic __left;
  logic __down;
  logic __right;
  logic __up;

  // @comb update()
  always_comb begin
    __left = 1'h0;
    __down = 1'h0;
    __right = 1'h0;
    __up = 1'h0;
    unique case (scancode)
      16'b1110000001101011:
        __left = 1'h1;
      16'b1110000001110010:
        __down = 1'h1;
      16'b1110000001110100:
        __right = 1'h1;
      16'b1110000001110101:
        __up = 1'h1;
      default: begin
        // Empty default for unique case completeness
      end
    endcase
  end // always_comb

  assign left = __left;
  assign down = __down;
  assign right = __right;
  assign up = __up;
endmodule
