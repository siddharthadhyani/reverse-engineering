PYTHON ?= python3

.PHONY: all test practice practice-opt clean

all: test practice

# Runs the parser tests; each test drives the scripts as a subprocess.
test:
	$(PYTHON) -m unittest discover -s tests -v

# Debug build of the practice target: readable, with symbols.
practice:
	$(MAKE) -C practice

# Release build: optimised and stripped, for comparing disassembly.
practice-opt:
	$(MAKE) -C practice opt

clean:
	rm -rf build
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
