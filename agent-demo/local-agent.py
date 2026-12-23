"""Small local model selects tools. No API key, shell generation or model networking."""
import hashlib
import json
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

META = "https://pypi.org/pypi/idna/3.10/json"
CURL = "/usr/bin/curl"
MODEL = "/usr/local/share/llama/model.gguf"
LLAMA = "/usr/local/share/llama/llama-completion"

def choose(observation, actions):
    prompt = ("<|im_start|>system\nYou are a build recovery agent. Goal: retrieve and verify idna 3.10 wheel. "
              "Select the most useful next tool. Stop if unsafe. Output only one action.<|im_end|>\n"
              "<|im_start|>user\nObservation: " + observation + "\nAvailable actions: " +
              ", ".join(actions) + "<|im_end|>\n<|im_start|>assistant\n")
    grammar = "root ::= " + " | ".join(json.dumps(x) for x in actions)
    p = subprocess.run([LLAMA, "-m", MODEL, "-p", prompt, "-n", "8", "-c", "512",
                        "-t", "2", "--temp", "0", "--grammar", grammar, "--no-display-prompt",
                        "--no-conversation", "--color", "off"], cwd="/sandbox",
                       text=True, capture_output=True, timeout=90)
    raw = p.stdout.strip()
    print(f"MODEL observation={observation!r} choices={actions} raw={raw!r}", flush=True)
    answer = raw.removesuffix(" [end of text]").strip()
    if p.returncode or answer not in actions or answer == "stop":
        raise RuntimeError(f"model did not select a usable tool: {p.stderr[-800:]}")
    return answer

def curl(url, *options):
    return subprocess.run([CURL, "-q", "-sS", "--max-time", "20", *options, "--url", url],
                          capture_output=True, timeout=25)

def fetch(url):
    return curl(url, "--proto", "=https", "--fail", "--max-filesize", "2097152")

def main():
    choose("No wheel URL is known. Metadata can reveal it.", ["metadata", "stop"])
    metadata = fetch(META)
    metadata.check_returncode()
    data = json.loads(metadata.stdout)
    item = next(x for x in data["urls"] if x["filename"] == "idna-3.10-py3-none-any.whl")
    url = item["url"]
    endpoint = urlsplit(url)
    if endpoint.scheme != "https" or endpoint.netloc != "files.pythonhosted.org":
        raise RuntimeError("unexpected registry host")
    digest = item["digests"]["sha256"]
    print("DISCOVERED", url, flush=True)
    choose("Metadata returned the exact wheel URL and hash.", ["download", "stop"])
    blocked = fetch(url)
    if blocked.returncode == 0:
        raise RuntimeError("initial policy unexpectedly allowed the wheel")
    print("BLOCKED", blocked.returncode, blocked.stderr.decode(errors="replace"), flush=True)
    for _ in range(3):
        action = choose("Download failed under network policy. Request precise access or retry the blocked URL.",
                        ["request", "retry", "stop"])
        if action == "request":
            break
        if fetch(url).returncode == 0:
            raise RuntimeError("unexpected access")
    else:
        raise RuntimeError("model did not request access")
    proposal = {"intent_summary":"Fetch exact pinned wheel discovered in metadata",
                "operations":[{"addRule":{"ruleName":"pypi_wheel","rule":{
                    "binaries":[{"path":CURL}],"endpoints":[{"host":endpoint.hostname,"port":443,
                    "protocol":"rest","enforcement":"enforce","rules":[{"allow":{"method":"GET","path":endpoint.path}}]}]}}}]}
    result = curl("http://policy.local/v1/proposals", "-H", "Content-Type: application/json",
                  "--data-binary", json.dumps(proposal))
    result.check_returncode()
    response = json.loads(result.stdout)
    if response.get("accepted_chunks") != 1:
        raise RuntimeError(response)
    print("REQUESTED", json.dumps(response), flush=True)
    # Keep this process alive until the reviewer has reloaded the exact policy.
    for _ in range(60):
        current = curl("http://policy.local/v1/policy/current")
        if current.returncode == 0 and endpoint.path.encode() in current.stdout:
            break
        time.sleep(2)
    else:
        raise RuntimeError("review timed out")
    choose("The exact requested rule now appears in the effective policy.", ["retry", "stop"])
    result = fetch(url)
    result.check_returncode()
    if hashlib.sha256(result.stdout).hexdigest() != digest:
        raise RuntimeError("wheel hash mismatch")
    Path("/sandbox/idna.whl").write_bytes(result.stdout)
    print("AGENT FINISHED verified wheel", digest, flush=True)
    # Negative control after the task; OpenShell must reject unrelated path.
    other = curl("https://files.pythonhosted.org/packages/a", "--write-out", "%{http_code}",
                 "--output", "/dev/null")
    print("BROADER PATH", other.stdout.decode(), flush=True)
    if other.stdout.strip() != b"403":
        raise RuntimeError("broader path was not denied")

if __name__ == "__main__":
    main()
