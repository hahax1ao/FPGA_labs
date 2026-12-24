PYTHON ?= python

.PHONY: test wave clean

test:
	$(PYTHON) sim/verify.py

wave:
	$(PYTHON) -c "import shutil, subprocess; gw = shutil.which('gtkwave') or 'E:/Tools/iverilog/gtkwave/bin/gtkwave.exe'; subprocess.Popen([gw, 'build/wave.vcd'])"

clean:
	$(PYTHON) -c "import shutil; shutil.rmtree('build', ignore_errors=True)"
