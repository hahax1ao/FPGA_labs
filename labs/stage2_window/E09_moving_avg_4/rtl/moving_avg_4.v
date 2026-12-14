`timescale 1ns/1ps

// ============================================================================
// E09: 4-Point Moving Average Filter (4 点滑动平均滤波器)
// Requirement:
//   data_out[n] = floor((x[n] + x[n-1] + x[n-2] + x[n-3]) / 4)
//   with x[k] = 0 for k < 0 after reset.
//   data_in  : 8-bit unsigned (0 ~ 255)
//   data_out : 8-bit unsigned (0 ~ 255), registered output
// ============================================================================
module moving_avg_4 (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_in,
    output reg  [7:0] data_out
);

    // TODO: 请先分析存储与加法位宽需求、绘制硬件框图并逐周期推演，再在此独立编写核心 RTL

endmodule
