`timescale 1ns/1ps

module tb_sliding_energy_detect;
    reg               clk;
    reg               rst_n;
    reg  signed [7:0] data_in;
    reg        [17:0] threshold;
    wire       [17:0] energy_out;
    wire              detect_out;

    sliding_energy_detect dut (
        .clk        (clk),
        .rst_n      (rst_n),
        .data_in    (data_in),
        .threshold  (threshold),
        .energy_out (energy_out),
        .detect_out (detect_out)
    );

    // 100 MHz clock (period = 10 ns)
    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer stim_fd;
    integer out_fd;
    integer scan_ret;
    integer in_val;
    integer thr_val;
    integer cycle_cnt;

    initial begin
        $dumpfile("build/wave.vcd");
        $dumpvars(0, tb_sliding_energy_detect);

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
        data_in   = 8'sd0;
        threshold = 18'd0;
        cycle_cnt = 0;

        @(posedge clk);
        @(posedge clk);

        // Release reset on negedge clk
        @(negedge clk);
        rst_n = 1'b1;

        // Stream stimulus: drive on negedge clk, sample right after posedge clk
        while (!$feof(stim_fd)) begin
            scan_ret = $fscanf(stim_fd, "%d %d\n", in_val, thr_val);
            if (scan_ret == 2) begin
                data_in   = in_val[7:0];
                threshold = thr_val[17:0];
                @(posedge clk);
                #1;
                if ((^energy_out === 1'bx) || (detect_out === 1'bx)) begin
                    $fdisplay(out_fd, "X X");
                end else begin
                    $fdisplay(out_fd, "%0d %0d", energy_out, detect_out);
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
