#!/usr/bin/env bash
# v0.1.12 supplies an official Docker driver, absent from v0.1.14 Linux release.
# Keep standalone v0.1.14 prover separate; all runtime components match v0.1.12.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -s)-$(uname -m)" = Linux-x86_64 ]]
mkdir -p .cache/runtime
cd .cache/runtime
base=https://github.com/ai-openshell/openshell/releases/download/v0.1.12
fetch() {
  local archive="$1" checksum="$2" binary="$3"
  curl -q -fLsS --proto '=https' --max-time 180 "$base/$archive" -o "$archive"
  printf '%s  %s\n' "$checksum" "$archive" | sha256sum -c -
  test "$(tar -tzf "$archive")" = "$binary"
  tar -xzf "$archive" "$binary"
}
fetch openshell-x86_64-unknown-linux-musl.tar.gz c7a405a031cd2900d04a6489980a01653b6adac003b821dba0d5cc0e46240b5d openshell
fetch openshell-gateway-x86_64-unknown-linux-gnu.tar.gz 7bc66d05fce1f374f5d1b3a03b85ffb3feeb89a90c3caec60fed597b7577b6b5 openshell-gateway
fetch openshell-driver-docker-x86_64-unknown-linux-gnu.tar.gz ac78851c1913aebde0fa952266f8cdd77515b67941ed3abaa165e81fd4733efc openshell-driver-docker
test "$(./openshell --version)" = "openshell 0.1.12"
