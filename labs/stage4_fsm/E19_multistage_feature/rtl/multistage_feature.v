`timescale 1ns/1ps

// E19: Multi-Stage Signal Feature Calculator (Datapath + Control FSM Separation)
// Spec: see spec.md in this lab directory.

module multistage_feature (
    input  wire               clk,
    input  wire               rst_n,
    input  wire signed [7:0]  i_in,
    input  wire signed [7:0]  q_in,
    output reg         [21:0] pwr_out,
    output reg  signed [21:0] diff_out,
    output reg  signed [21:0] cross_out,
    output reg                feat_done
);

    // TODO: 1. 前端连续 8 点窗口累加与快照锁存（cnt / sum / snap / win_done）

    // TODO: 2. 后端控制通路：多状态 FSM（状态转移 + 控制信号译码）

    // TODO: 3. 后端共享数据通路：单有符号乘法器复用 + 中间寄存器 + 输出加减提交

endmodule
