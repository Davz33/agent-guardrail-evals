CXX ?= c++
CXXFLAGS ?= -O2 -std=c++17 -Wall -Wextra

.PHONY: all clean

all: build/guardrail_eval

build/guardrail_eval: src/main.cpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -o $@ $<

clean:
	rm -rf build
