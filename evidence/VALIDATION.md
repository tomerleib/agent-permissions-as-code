# Verification record

- Python 3.12.16, Linux x86_64.
- Upstream standalone prover artifact `openshell-prover-x86_64-unknown-linux-musl.tar.gz` from v0.1.14; its SHA-256 matched the release's checksum listing before extracting.
- Native binary reported version 0.1.14.
- 28 tests passed, including two real binary tests (positive/negative boundary and unsupported MCP), mock API backend and CLI workflow tests.
- Native demo CLI exited 0 after narrow proof passed all five domains, broad proof returned the exact POST /deploy counterexample, premature apply failed, explicit lab test-only approval was supplied and simulated state was updated.
- Native proof excerpts in this directory are actual outputs with only the temporary policy path fields removed. They do not claim runtime enforcement.
- Docker daemon/tool and OpenShell gateway/CLI unavailable in the build environment. The runtime smoke and GitHub-hosted workflows were not executed; run them on an approved local Mac/Docker host / repository. No production accounts/data or model calls were used.
