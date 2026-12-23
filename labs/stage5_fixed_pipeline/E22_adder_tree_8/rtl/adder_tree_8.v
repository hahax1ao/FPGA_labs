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
    // Stage 1: 4 个并行有符号加法器 (W -> W+1) 与 4 个 Stage 1 流水寄存器
    reg signed [W:0] stage1_sum0, stage1_sum1, stage1_sum2, stage1_sum3;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage1_sum0 <= $signed({(W+1){1'b0}});
            stage1_sum1 <= $signed({(W+1){1'b0}});
            stage1_sum2 <= $signed({(W+1){1'b0}});
            stage1_sum3 <= $signed({(W+1){1'b0}});
        end else begin
            stage1_sum0 <= $signed({in0[W-1], in0}) + $signed({in1[W-1], in1});
            stage1_sum1 <= $signed({in2[W-1], in2}) + $signed({in3[W-1], in3});
            stage1_sum2 <= $signed({in4[W-1], in4}) + $signed({in5[W-1], in5});
            stage1_sum3 <= $signed({in6[W-1], in6}) + $signed({in7[W-1], in7});
        end
    end

    // Stage 2: 2 个并行有符号加法器 (W+1 -> W+2) 与 2 个 Stage 2 流水寄存器
    reg signed [W+1:0] stage2_sum0, stage2_sum1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage2_sum0 <= $signed({(W+2){1'b0}});
            stage2_sum1 <= $signed({(W+2){1'b0}});
        end else begin
            stage2_sum0 <= $signed({stage1_sum0[W], stage1_sum0}) + $signed({stage1_sum1[W], stage1_sum1});
            stage2_sum1 <= $signed({stage1_sum2[W], stage1_sum2}) + $signed({stage1_sum3[W], stage1_sum3});
        end
    end

    // Stage 3: 1 个有符号加法器 (W+2 -> W+3) 与输出寄存器 sum_out
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum_out <= $signed({(W+3){1'b0}});
        end else begin
            sum_out <= $signed({stage2_sum0[W+1], stage2_sum0}) + $signed({stage2_sum1[W+1], stage2_sum1});
        end
    end

endmodule
