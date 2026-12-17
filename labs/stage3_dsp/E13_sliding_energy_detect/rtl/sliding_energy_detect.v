`timescale 1ns/1ps

// ============================================================================
// Lab E13: 8-Point Sliding Window Energy Detector (sliding_energy_detect)
// Interface: V1 pure functional (clk, rst_n, data_in, threshold, energy_out, detect_out)
// ============================================================================

module sliding_energy_detect (
    input  wire              clk,
    input  wire              rst_n,
    input  wire signed [7:0] data_in,
    input  wire       [17:0] threshold,
    output reg        [17:0] energy_out,
    output reg               detect_out
);

    reg [15:0] buffer [0:7];
    wire signed [15:0] data_in_2;
    assign data_in_2 = $signed(data_in) * $signed(data_in); 
    wire [17:0] next_energy = energy_out + {{2{1'b0}}, data_in_2} - {{2{1'b0}}, buffer[7]};
    integer i;
    
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin
            for(i = 0; i < 8; i = i + 1) begin
                buffer[i] <= 16'd0;
            end
            energy_out <= 18'd0;
            detect_out <= 1'b0;
        end else begin
            for(i = 7; i > 0; i = i - 1) begin
                buffer[i] <= buffer[i-1];
            end
            buffer[0] <= data_in_2[15:0];
            energy_out <= next_energy[17:0];
            detect_out <= (next_energy[17:0] >= threshold);
        end
    end

endmodule
