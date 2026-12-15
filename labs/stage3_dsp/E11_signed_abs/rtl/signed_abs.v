`timescale 1ns/1ps

// ============================================================================
// Lab E11: Signed Signal Absolute Value (signed_abs)
// Interface: V1 pure functional (clk, rst_n, data_in, data_out)
// ============================================================================

module signed_abs (
    input  wire              clk,
    input  wire              rst_n,
    input  wire signed [7:0] data_in,
    output reg         [7:0] data_out
);

    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin
            data_out <= 8'd0;
        end else begin
             if(data_in[7] == 1'b0) begin
                 data_out <= $unsigned(data_in);
             end else begin
                 data_out <= ~$unsigned(data_in) + 8'd1;
             end
        end
    end

endmodule
