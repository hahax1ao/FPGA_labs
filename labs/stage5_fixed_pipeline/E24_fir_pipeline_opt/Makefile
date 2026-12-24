PYTHON ?= python
PERIOD ?= 8.0

.PHONY: test wave synth_base synth_pipe synth clean

test:
	$(PYTHON) sim/verify.py

wave:
	$(PYTHON) -c "import shutil, subprocess; gw = shutil.which('gtkwave') or 'E:/Tools/iverilog/gtkwave/bin/gtkwave.exe'; subprocess.Popen([gw, 'build/wave.vcd'])"

synth_base:
	$(PYTHON) synth/run_vivado.py base $(PERIOD)

synth_pipe:
	$(PYTHON) synth/run_vivado.py pipe $(PERIOD)

synth:
	$(PYTHON) synth/run_vivado.py both $(PERIOD)

clean:
	$(PYTHON) -c "import shutil; shutil.rmtree('build', ignore_errors=True)"
