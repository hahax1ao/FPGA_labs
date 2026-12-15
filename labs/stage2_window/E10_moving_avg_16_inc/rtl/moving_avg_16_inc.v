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

    reg [7:0] buffer [0:15];
    reg [11:0] sum;  
    wire [12:0] next_sum = sum + {{4{1'b0}}, data_in} - {{4{1'b0}}, buffer[15]};
    integer i;
    
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin
            for(i = 0; i < 16; i = i + 1) begin
                buffer[i] <= 8'd0;
            end
            sum       <= 12'd0;
            data_out   <= 8'd0;
        end else begin
            for(i = 15; i > 0; i = i - 1) begin
                buffer[i] <= buffer[i-1];
            end
            buffer[0] <= data_in;
            sum <= next_sum[11:0];
            data_out <= next_sum[11:4];  
        end
    end

endmodule
