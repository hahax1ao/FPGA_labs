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
    localparam integer SHIFT = IN_F - OUT_F;
    localparam signed [IN_W:0] HALF = $signed({{IN_W{1'b0}}, 1'b1} <<< (SHIFT - 1));
    localparam signed [OUT_W-1:0] MAX_OUT = $signed({1'b0, {(OUT_W-1){1'b1}}}); // 01111...111
    localparam signed [OUT_W-1:0] MIN_OUT = $signed({1'b1, {(OUT_W-1){1'b0}}}); // 10000...000
    // TODO: 2. 截断通道：算术右移 >>> SHIFT，再执行有符号饱和钳位
    wire signed [IN_W-1:0] trunc_temp = data_in >>> SHIFT;
    // TODO: 3. 舍入通道：先符号扩展至 IN_W+1 位加 HALF，再算术右移 >>> SHIFT，最后执行有符号饱和钳位并产生 sat_flag
    wire signed [IN_W:0] round_temp = ($signed({{1{data_in[IN_W-1]}}, data_in}) + HALF) >>> SHIFT;
    // TODO: 4. 异步低有效复位 + posedge clk 同步寄存输出 trunc_out / round_out / sat_flag
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            trunc_out <= {OUT_W{1'b0}};
            round_out <= {OUT_W{1'b0}};
            sat_flag  <= 0;
        end else begin
            // 截断通道饱和钳位
            if (trunc_temp > MAX_OUT) begin
                trunc_out <= MAX_OUT;
            end else if (trunc_temp < MIN_OUT) begin
                trunc_out <= MIN_OUT;
            end else begin
                trunc_out <= $signed(trunc_temp[OUT_W-1:0]);
            end

            // 舍入通道饱和钳位
            if (round_temp > MAX_OUT) begin
                round_out <= MAX_OUT;
                sat_flag  <= 1'b1; // 饱和标志置位
            end else if (round_temp < MIN_OUT) begin
                round_out <= MIN_OUT;
                sat_flag  <= 1'b1; // 饱和标志置位
            end else begin
                round_out <= $signed(round_temp[OUT_W-1:0]); // 截取有效位宽
                sat_flag  <= 1'b0; // 未发生饱和，标志清零
            end
        end
    end
endmodule
