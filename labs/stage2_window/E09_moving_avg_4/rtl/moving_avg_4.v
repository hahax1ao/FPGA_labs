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

    reg [7:0] buffer [0:2];  
    wire [9:0] sum;  // 10-bit wire to hold the sum of 4 samples
    assign sum = buffer[0] + buffer[1] + buffer[2] + data_in;  // Sum of the current and previous 3 samples
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin
            buffer[0] <= 8'd0;
            buffer[1] <= 8'd0;
            buffer[2] <= 8'd0;
            data_out   <= 8'd0;
        end else begin
            buffer[2] <= buffer[1];
            buffer[1] <= buffer[0];
            buffer[0] <= data_in;
            data_out <= sum  >>2;  
        end
    end

endmodule
