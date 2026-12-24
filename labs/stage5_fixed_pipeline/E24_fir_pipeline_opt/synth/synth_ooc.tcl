# ============================================================================
# E24: Vivado Out-of-Context (OOC) Synthesis & Timing Report Script
# Usage: vivado -mode batch -nojournal -nolog -source synth_ooc.tcl \
#               -tclargs <top_module> <rtl_file> <period_ns> <out_dir> <part>
# ============================================================================

if {$argc < 5} {
    puts "ERROR: Expected 5 arguments: <top> <rtl_file> <period_ns> <out_dir> <part>"
    exit 1
}

set top_name  [lindex $argv 0]
set rtl_file  [lindex $argv 1]
set period_ns [lindex $argv 2]
set out_dir   [lindex $argv 3]
set part_name [lindex $argv 4]

file mkdir $out_dir

read_verilog $rtl_file
synth_design -top $top_name -part $part_name -mode out_of_context

create_clock -name clk -period $period_ns [get_ports clk]

report_timing_summary -file "${out_dir}/timing_summary.rpt"
report_timing -max_paths 5 -nworst 1 -path_type full_clock_expanded -file "${out_dir}/timing_paths.rpt"
report_utilization -file "${out_dir}/utilization.rpt"

exit
