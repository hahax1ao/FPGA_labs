`timescale 1ns/1ps

// ============================================================================
// E05: Adjacent Data Difference (相邻数据差分计算)
// Requirement:
//   data_out[n] = data_in[n] - data_in[n-1], with data_in[-1] = 0 after reset.
//   data_in  : 8-bit unsigned (0 ~ 255)
//   data_out : 9-bit signed   (-255 ~ +255), registered output
// ============================================================================
module adjacent_diff (
    input  wire              clk,
    input  wire              rst_n,
    input  wire       [7:0]  data_in,
    output reg signed [8:0]  data_out
);

    // TODO: 请先完成硬件框图与逐周期推演，再在此独立编写核心 RTL 逻辑
    reg [7:0] prev_data;  // 用于存储前一个时钟周期的输入数据

    always @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin
            data_out <= 9'sd0;
            prev_data <= 8'd0;
        end else begin
            data_out <= $signed({1'b0, data_in}) - $signed({1'b0, prev_data});
            prev_data <= data_in;
        end
    end

endmodule
