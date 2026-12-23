#!/usr/bin/env bash
# Acquire only the standalone, pinned verifier. No gateway install.
set -euo pipefail
cd "$(dirname "$0")/.."
version=v0.1.14
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) platform=x86_64-unknown-linux-musl ;;
  Linux-aarch64|Linux-arm64) platform=aarch64-unknown-linux-musl ;;
  Darwin-arm64) platform=aarch64-apple-darwin ;;
  *) echo "Unsupported platform; see pinned OpenShell support matrix" >&2; exit 2 ;;
esac
archive="openshell-prover-$platform.tar.gz"
checksums=openshell-prover-checksums-sha256.txt
url="https://github.com/ai-openshell/openshell/releases/download/$version"
mkdir -p .cache
cd .cache
curl --fail --show-error --location --max-time 180 "$url/$archive" -o "$archive"
curl --fail --show-error --location --max-time 180 "$url/$checksums" -o "$checksums"
grep -F " $archive" "$checksums" | grep -E "  ?[^ ]+\.tar\.gz$" > selected.sha256
test "$(wc -l < selected.sha256 | tr -d ' ')" = 1
if command -v sha256sum >/dev/null; then
  sha256sum -c selected.sha256
else
  shasum -a 256 -c selected.sha256
fi
# The release archive's sole member is openshell-prover.
test "$(tar -tzf "$archive")" = openshell-prover
tar -xzf "$archive" openshell-prover
./openshell-prover --version
