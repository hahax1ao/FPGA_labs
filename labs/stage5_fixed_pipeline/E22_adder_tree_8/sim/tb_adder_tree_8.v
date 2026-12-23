`timescale 1ns/1ps

module tb_adder_tree_8;
    localparam integer W = 16;

    reg                 clk;
    reg                 rst_n;
    reg  signed [W-1:0] in0, in1, in2, in3, in4, in5, in6, in7;
    wire signed [W+2:0] sum_out;

    adder_tree_8 #(
        .W (W)
    ) dut (
        .clk     (clk),
        .rst_n   (rst_n),
        .in0     (in0),
        .in1     (in1),
        .in2     (in2),
        .in3     (in3),
        .in4     (in4),
        .in5     (in5),
        .in6     (in6),
        .in7     (in7),
        .sum_out (sum_out)
    );

    // 100 MHz clock (period = 10 ns)
    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer stim_fd;
    integer out_fd;
    integer scan_ret;
    integer v0, v1, v2, v3, v4, v5, v6, v7;
    integer cycle_cnt;

    initial begin
        $dumpfile("build/wave.vcd");
        $dumpvars(0, tb_adder_tree_8);

        stim_fd = $fopen("build/stim.txt", "r");
        if (stim_fd == 0) begin
            $display("[TB ERROR] Cannot open build/stim.txt");
            $finish;
        end

        out_fd = $fopen("build/sim_out.txt", "w");
        if (out_fd == 0) begin
            $display("[TB ERROR] Cannot open build/sim_out.txt");
            $finish;
        end

        // Apply reset across 2 rising clock edges
        rst_n     = 1'b0;
        in0       = 16'sd0;
        in1       = 16'sd0;
        in2       = 16'sd0;
        in3       = 16'sd0;
        in4       = 16'sd0;
        in5       = 16'sd0;
        in6       = 16'sd0;
        in7       = 16'sd0;
        cycle_cnt = 0;

        @(posedge clk);
        @(posedge clk);

        // Release reset on negedge clk
        @(negedge clk);
        rst_n = 1'b1;

        // Stream stimulus: drive on negedge clk, sample right after posedge clk
        while (!$feof(stim_fd)) begin
            scan_ret = $fscanf(stim_fd, "%d %d %d %d %d %d %d %d\n",
                               v0, v1, v2, v3, v4, v5, v6, v7);
            if (scan_ret == 8) begin
                in0 = v0[W-1:0];
                in1 = v1[W-1:0];
                in2 = v2[W-1:0];
                in3 = v3[W-1:0];
                in4 = v4[W-1:0];
                in5 = v5[W-1:0];
                in6 = v6[W-1:0];
                in7 = v7[W-1:0];
                @(posedge clk);
                #1;
                if (^sum_out === 1'bx) begin
                    $fdisplay(out_fd, "X");
                end else begin
                    $fdisplay(out_fd, "%0d", sum_out);
                end
                cycle_cnt = cycle_cnt + 1;
                @(negedge clk);
            end
        end

        $fclose(stim_fd);
        $fclose(out_fd);
        $finish;
    end
endmodule
