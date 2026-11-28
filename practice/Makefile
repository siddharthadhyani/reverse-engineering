CC ?= cc
CFLAGS ?= -Wall -Wextra -std=c11
BUILD := ../build

.PHONY: all opt clean

all: $(BUILD)/hello-O0
opt: $(BUILD)/hello-O2

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/hello-O0: hello.c | $(BUILD)
	$(CC) $(CFLAGS) -O0 -g -o $@ $<

$(BUILD)/hello-O2: hello.c | $(BUILD)
	$(CC) $(CFLAGS) -O2 -s -o $@ $<

clean:
	rm -rf $(BUILD)
