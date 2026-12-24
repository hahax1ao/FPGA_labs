`timescale 1ns/1ps

// E23: 3-Stage Pipelined Fixed-Point Affine MAC with Rounding & Saturation
// Spec: see spec.md in this lab directory.

module pipe3_mac #(
    parameter signed [31:0] K_OFFSET = -32'sd38426
) (
    input  wire               clk,
    input  wire               rst_n,
    input  wire signed [15:0] x_in,
    input  wire signed [15:0] w_in,
    input  wire signed [15:0] b_in,
    output reg  signed [15:0] y_out,
    output reg                sat_flag
);

    // TODO: 1. Stage 1：16x16 有符号全精度乘法 (Q10.21) + 旁路偏置预加对齐 (b_in + K_OFFSET)

    // TODO: 2. Stage 2：偏置左移对齐 (<<< 12) 与单级 33 位有符号全精度加法 (Q11.21)

    // TODO: 3. Stage 3：34 位防溢出四舍五入 (+2048 后 >>> 12) + 有符号 16-bit 饱和钳位，同拍输出 y_out 与 sat_flag

endmodule
