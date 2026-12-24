"""Compare fzf's own --bench mode in both finders. Run bench/run.sh --fzf-scan."""
import os
import re
import statistics
import subprocess
import sys
import tempfile

pulse, fzf = sys.argv[1:]
for name in ("FZF_DEFAULT_OPTS", "FZF_DEFAULT_OPTS_FILE"):
    os.environ.pop(name, None)


def run(app, query, path, *options, **env):
    with open(path) as source:
        return subprocess.run([app, "--filter", query, *options], stdin=source, capture_output=True,
                              env={**os.environ, **env}).stdout


services = ["gateway", "payments", "search", "inventory", "auth", "metrics"]
with tempfile.NamedTemporaryFile(mode="w") as fixture:
    fixture.writelines(f"src/{services[i % 6]}/shard-{i:05}/handler_{i % 97:02}_test.go\n" for i in range(50_000))
    fixture.flush()
    cases = [("Words", "/usr/share/dict/words", q) for q in ("abc", "a", "ing", "zebra")]
    cases += [("Paths", fixture.name, q) for q in ("s", "srh", "pym49")]
    print("Average ms per scan, median of 6 alternating runs of 300 ms")
    print("| List | Query | Matches | Pulse | fzf | Pulse, 1 thread | fzf, 1 thread |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for label, path, query in cases:
        expected = run(fzf, query, path)
        if run(pulse, query, path) != expected:
            raise SystemExit(f"Different results for {query}")
        cells = []
        for single in (False, True):
            times = {pulse: [], fzf: []}
            for i in range(6):
                for app in (pulse, fzf)[::1 if i % 2 == 0 else -1]:
                    options = ["--threads=1"] if single and app == fzf else []
                    env = {"BLOOD_THREADS": "1"} if single and app == pulse else {}
                    output = run(app, query, path, "--bench", "300ms", *options, **env).decode()
                    times[app].append(float(re.search(r"avg: ([\d.]+)ms", output)[1]))
            cells += [f"{statistics.median(times[app]):.2f}" for app in (pulse, fzf)]
        print(f"| {label} | `{query}` | {len(expected.splitlines()):,} | " + " | ".join(cells) + " |", flush=True)
