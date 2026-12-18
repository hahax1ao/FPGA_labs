`timescale 1ns/1ps

// ============================================================================
// Lab E17: Threshold Detection & Consecutive Exceedance FSM (threshold_detect)
// Interface: V1 data (clk, rst_n, data_in, threshold, alarm_out)
// ============================================================================

module threshold_detect (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] data_in,
    input  wire [7:0] threshold,
    output reg        alarm_out
);

    localparam NORMAL = 1'b0;
    localparam ALARM  = 1'b1;

    reg state;
    reg [1:0] cnt;

    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin
            state <= NORMAL;
            cnt <= 2'd0;
            alarm_out <= 1'b0;
        end else begin
            case(state)
                NORMAL: begin
                    if(data_in >= threshold) begin
                        if(cnt == 2'd3) begin
                            state <= ALARM;
                            alarm_out <= 1'b1;
                            cnt <= 2'd0;
                        end else begin 
                            cnt <= cnt + 2'd1;
                        end
                    end else begin
                        cnt <= 2'd0;
                    end
                end
                ALARM: begin
                    if(data_in < threshold) begin
                        if(cnt == 2'd1) begin
                            state <= NORMAL;
                            alarm_out <= 1'b0;
                            cnt <= 2'd0;
                        end else begin
                            cnt <= cnt + 2'd1;
                        end
                    end else begin
                        cnt <= 2'd0;
                    end
                end
            endcase
        end
    end

endmodule
