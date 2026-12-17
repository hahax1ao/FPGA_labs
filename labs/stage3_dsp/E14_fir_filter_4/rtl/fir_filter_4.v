`timescale 1ns/1ps

// ============================================================================
// Lab E14: 4-Tap Direct-Form FIR Filter (fir_filter_4)
// Interface: V1 pure functional (clk, rst_n, data_in, data_out)
// ============================================================================

module fir_filter_4 #(
    parameter signed [7:0] H0 =  8'sd3,
    parameter signed [7:0] H1 = -8'sd5,
    parameter signed [7:0] H2 =  8'sd7,
    parameter signed [7:0] H3 = -8'sd2
) (
    input  wire               clk,
    input  wire               rst_n,
    input  wire signed [7:0]  data_in,
    output reg  signed [17:0] data_out
);

    reg signed [7:0] buffer [0:2];
    integer i;
    wire signed [17:0] next_data_out = (H0 * $signed(data_in) + H1 * $signed(buffer[0])) + (H2 * $signed(buffer[1]) + H3 * $signed(buffer[2]));
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin
            for(i = 0; i < 3; i = i + 1) begin
                buffer[i] <= 8'sd0;
            end
            data_out   <= 18'sd0;
        end else begin
            for(i = 2; i > 0; i = i - 1) begin
                buffer[i] <= buffer[i-1];
            end
            buffer[0] <= data_in;
            data_out <= next_data_out;
        end
    end

endmodule
