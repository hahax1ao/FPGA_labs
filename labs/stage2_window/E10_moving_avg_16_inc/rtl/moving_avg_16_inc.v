`timescale 1ns/1ps

// ============================================================================
// E10: 16-Point Incremental Moving Average Filter (16 点增量式滑动平均)
// Requirement:
//   S[n]        = S[n-1] + x[n] - x[n-16], with x[k] = 0 (k < 0), S[-1] = 0
//   data_out[n] = floor(S[n] / 16)
//   data_in  : 8-bit unsigned (0 ~ 255)
//   data_out : 8-bit unsigned (0 ~ 255), registered output
// ============================================================================
module moving_avg_16_inc (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_in,
    output reg  [7:0] data_out
);

    // TODO: 请先分析延迟线深度、累加器位宽与中间运算峰值，再在此独立编写增量式 RTL

endmodule
