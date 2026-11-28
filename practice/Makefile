CC ?= cc
CFLAGS ?= -Wall -Wextra -std=c11
BUILD := ../build

.PHONY: all opt idioms idioms-opt clean

all: $(BUILD)/hello-O0
opt: $(BUILD)/hello-O2
idioms: $(BUILD)/idioms
idioms-opt: $(BUILD)/idioms-O2

$(BUILD):
	mkdir -p $(BUILD)

$(BUILD)/hello-O0: hello.c | $(BUILD)
	$(CC) $(CFLAGS) -O0 -g -o $@ $<

$(BUILD)/hello-O2: hello.c | $(BUILD)
	$(CC) $(CFLAGS) -O2 -s -o $@ $<

$(BUILD)/idioms: idioms.c | $(BUILD)
	$(CC) $(CFLAGS) -O0 -g -o $@ $<

$(BUILD)/idioms-O2: idioms.c | $(BUILD)
	$(CC) $(CFLAGS) -O2 -s -o $@ $<

clean:
	rm -rf $(BUILD)
