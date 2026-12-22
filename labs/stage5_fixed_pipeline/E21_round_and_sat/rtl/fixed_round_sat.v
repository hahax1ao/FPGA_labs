`timescale 1ns/1ps

// E21: Fixed-Point Truncation, Rounding (Round-Half-Up), and Signed Saturation
// Spec: see spec.md in this lab directory.

module fixed_round_sat #(
    parameter integer IN_W  = 33,
    parameter integer IN_F  = 21,
    parameter integer OUT_W = 16,
    parameter integer OUT_F = 9
) (
    input  wire                     clk,
    input  wire                     rst_n,
    input  wire signed [IN_W-1:0]   data_in,
    output reg  signed [OUT_W-1:0]  trunc_out,
    output reg  signed [OUT_W-1:0]  round_out,
    output reg                      sat_flag
);

    // TODO: 1. 推导 SHIFT, HALF 以及目标位宽有符号极值 MAX_OUT / MIN_OUT（注意位宽与有符号类型）

    // TODO: 2. 截断通道：算术右移 >>> SHIFT，再执行有符号饱和钳位

    // TODO: 3. 舍入通道：先符号扩展至 IN_W+1 位加 HALF，再算术右移 >>> SHIFT，最后执行有符号饱和钳位并产生 sat_flag

    // TODO: 4. 异步低有效复位 + posedge clk 同步寄存输出 trunc_out / round_out / sat_flag

endmodule
