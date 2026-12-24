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

    // Stage 1: 16x16 有符号全精度乘法 (Q10.21) + 旁路偏置预加对齐 (b_in + K_OFFSET)
    localparam integer SHIFT = 12;
    localparam signed [15:0] MAX_OUT = 16'sh7fff; // +32767
    localparam signed [15:0] MIN_OUT = 16'sh8000; // -32768

    reg signed [31:0] s1_mul;
    reg signed [32:0] s1_bias;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            s1_mul  <= 32'sd0;
            s1_bias <= 33'sd0;
        end else begin
            s1_mul  <= x_in * w_in;
            s1_bias <= $signed({{17{b_in[15]}}, b_in}) + $signed({K_OFFSET[31], K_OFFSET});
        end
    end

    // Stage 2: 偏置左移对齐 (<<< 12) 与单级 33 位有符号全精度加法 (Q11.21)
    reg signed [32:0] s2_out;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            s2_out <= 33'sd0;
        end else begin
            s2_out <= $signed({s1_mul[31], s1_mul}) + (s1_bias <<< SHIFT);
        end
    end

    // Stage 3: 34 位防溢出四舍五入 (+2048 后 >>> 12) + 有符号 16-bit 饱和钳位
    wire signed [33:0] round_temp = ($signed({s2_out[32], s2_out}) + 34'sd2048) >>> SHIFT;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            y_out    <= 16'sd0;
            sat_flag <= 1'b0;
        end else begin
            if (round_temp > 34'sd32767) begin
                y_out    <= MAX_OUT;
                sat_flag <= 1'b1;
            end else if (round_temp < -34'sd32768) begin
                y_out    <= MIN_OUT;
                sat_flag <= 1'b1;
            end else begin
                y_out    <= $signed(round_temp[15:0]);
                sat_flag <= 1'b0;
            end
        end
    end
endmodule
