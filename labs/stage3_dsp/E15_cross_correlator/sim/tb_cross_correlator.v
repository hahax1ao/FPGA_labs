`timescale 1ns/1ps

module tb_cross_correlator;
    reg                clk;
    reg                rst_n;
    reg  signed [7:0]  data_x;
    reg  signed [7:0]  data_y;
    wire signed [18:0] corr_out;

    cross_correlator dut (
        .clk      (clk),
        .rst_n    (rst_n),
        .data_x   (data_x),
        .data_y   (data_y),
        .corr_out (corr_out)
    );

    // 100 MHz clock (period = 10 ns)
    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer stim_fd;
    integer out_fd;
    integer scan_ret;
    integer in_x;
    integer in_y;
    integer cycle_cnt;

    initial begin
        $dumpfile("build/wave.vcd");
        $dumpvars(0, tb_cross_correlator);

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
        data_x    = 8'sd0;
        data_y    = 8'sd0;
        cycle_cnt = 0;

        @(posedge clk);
        @(posedge clk);

        // Release reset on negedge clk
        @(negedge clk);
        rst_n = 1'b1;

        // Stream stimulus: drive on negedge clk, sample right after posedge clk
        while (!$feof(stim_fd)) begin
            scan_ret = $fscanf(stim_fd, "%d %d\n", in_x, in_y);
            if (scan_ret == 2) begin
                data_x = in_x[7:0];
                data_y = in_y[7:0];
                @(posedge clk);
                #1;
                if (^corr_out === 1'bx) begin
                    $fdisplay(out_fd, "X");
                end else begin
                    $fdisplay(out_fd, "%0d", corr_out);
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
