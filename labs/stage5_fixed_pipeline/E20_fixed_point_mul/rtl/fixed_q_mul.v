`timescale 1ns/1ps

// E20: Fixed-Point Q-Format Representation & Affine Multiplication
// Spec: see spec.md in this lab directory.

module fixed_q_mul #(
    parameter integer       FX       = 9,
    parameter integer       FW       = 12,
    parameter integer       FB       = 9,
    parameter signed [31:0] K_OFFSET = -32'sd38426
) (
    input  wire               clk,
    input  wire               rst_n,
    input  wire signed [15:0] x_in,
    input  wire signed [15:0] w_in,
    input  wire signed [19:0] b_in,
    output reg  signed [31:0] prod_out,
    output reg  signed [32:0] y_out
);

    
    localparam integer SHIFT = FX + FW - FB;
    
    wire signed [31:0] mul = x_in * w_in;
    
    wire signed [32:0] b_ext = $signed({{13{b_in[19]}},b_in}) + $signed({K_OFFSET[31],K_OFFSET});
    
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            prod_out <= 32'sd0;
            y_out    <= 33'sd0;
        end else begin
            prod_out <= mul;
            y_out    <= $signed({mul[31], mul}) + (b_ext <<< SHIFT);
        end
    end

endmodule
