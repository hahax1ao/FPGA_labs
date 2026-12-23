`timescale 1ns/1ps

// E22: 8-Input Signed Pipelined Balanced Adder Tree (3-Stage Pipeline)
// Spec: see spec.md in this lab directory.

module adder_tree_8 #(
    parameter integer W = 16
) (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire signed [W-1:0]  in0,
    input  wire signed [W-1:0]  in1,
    input  wire signed [W-1:0]  in2,
    input  wire signed [W-1:0]  in3,
    input  wire signed [W-1:0]  in4,
    input  wire signed [W-1:0]  in5,
    input  wire signed [W-1:0]  in6,
    input  wire signed [W-1:0]  in7,
    output reg  signed [W+2:0]  sum_out
);

    // TODO: 1. Stage 1：4 个并行有符号加法器 (W -> W+1) 与 4 个 Stage 1 流水寄存器

    // TODO: 2. Stage 2：2 个并行有符号加法器 (W+1 -> W+2) 与 2 个 Stage 2 流水寄存器

    // TODO: 3. Stage 3：1 个有符号加法器 (W+2 -> W+3) 与输出寄存器 sum_out（注意异步复位全清零）

endmodule
