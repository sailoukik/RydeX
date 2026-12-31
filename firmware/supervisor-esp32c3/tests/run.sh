#!/bin/sh
# Checks the power state machine on the PC. No hardware needed.
set -e
cd "$(dirname "$0")"
out=$(mktemp -d); trap 'rm -rf "$out"' EXIT
g++ -std=c++11 -Wall -Wextra -Werror -fsanitize=undefined test_power_fsm.cpp -o "$out/t"
"$out/t"
