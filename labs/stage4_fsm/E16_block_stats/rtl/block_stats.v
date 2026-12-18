`timescale 1ns/1ps

// ============================================================================
// Lab E16: Fixed-Length 8-Sample Block Statistics (block_stats)
// Interface: V1 data + block_done pulse (clk, rst_n, data_in, sum_out, max_out, block_done)
// ============================================================================

module block_stats (
    input  wire        clk,
    input  wire        rst_n,
    input  wire [7:0]  data_in,
    output reg  [10:0] sum_out,
    output reg  [7:0]  max_out,
    output reg         block_done
);

    reg [10:0] acc_sum;
    reg [7:0] acc_max;
    reg [2:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin
            acc_sum <= 11'd0;
            acc_max <= 8'd0;
            cnt <= 3'd0;
            sum_out <= 11'd0;
            max_out <= 8'd0;
            block_done <= 1'b0;
        end else begin
            if(cnt < 3'd7) begin
                acc_sum <= acc_sum + {3'b0,data_in};
                acc_max <= (data_in > acc_max) ? data_in : acc_max;
                cnt <= cnt + 3'd1;
                block_done <= 1'b0;
            end else begin
                acc_sum <= 11'd0;
                acc_max <= 8'd0;
                cnt <= 3'd0;
                sum_out <= acc_sum + {3'b0,data_in};
                max_out <= (data_in > acc_max) ? data_in : acc_max;
                block_done <= 1'b1;
            end
        end
    end

endmodule
