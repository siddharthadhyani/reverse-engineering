PYTHON ?= python3
SCRIPTS := $(sort $(wildcard scripts/*.py))

.PHONY: all test check practice practice-opt practice-idioms clean

all: check test practice

# Runs the parser tests; each test drives the scripts as a subprocess.
test:
	$(PYTHON) -m unittest discover -s tests -v

# Compiles every script without running it, so a syntax error in a tool that no
# test happens to touch still fails fast.
check:
	$(PYTHON) -m py_compile $(SCRIPTS) $(sort $(wildcard tests/*.py))

# Debug build of the practice target: readable, with symbols.
practice:
	$(MAKE) -C practice

# Release build: optimised and stripped, for comparing disassembly.
practice-opt:
	$(MAKE) -C practice opt

# Second target: jump tables, byte loops and vectorised string code.
practice-idioms:
	$(MAKE) -C practice idioms idioms-opt

clean:
	rm -rf build
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
