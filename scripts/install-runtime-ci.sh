#!/usr/bin/env bash
# Official v0.1.14 artifacts. Linux x86_64 only; scripts/install-prover.sh is portable.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -s)-$(uname -m)" = Linux-x86_64 ]]
mkdir -p .cache
cd .cache
base=https://github.com/ai-openshell/openshell/releases/download/v0.1.14
archive=openshell-x86_64-unknown-linux-musl.tar.gz
curl -q -fLsS --proto '=https' --max-time 180 "$base/$archive" -o "$archive"
printf '%s  %s\n' 227cdf8cc2f02441002e8a4d5a85292acc2ee2dc83446233e6f14f57f64dbfbb "$archive" | sha256sum -c -
test "$(tar -tzf "$archive")" = openshell
tar -xzf "$archive" openshell
test "$(./openshell --version)" = "openshell 0.1.14"
