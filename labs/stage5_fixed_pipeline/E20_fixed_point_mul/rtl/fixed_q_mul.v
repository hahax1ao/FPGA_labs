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

    // TODO: 1. 推导对齐移位量 SHIFT = FX + FW - FB

    // TODO: 2. 计算全精度有符号乘积 (Q6.9 * Q3.12 -> Q10.21, 32-bit signed)

    // TODO: 3. 计算 (b_in + K_OFFSET) 并进行足够位宽的符号扩展与左移对齐

    // TODO: 4. 计算全精度仿射和 (Q11.21, 33-bit signed) 并在 posedge clk 同步寄存输出

endmodule
