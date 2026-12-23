"""Compare per-iteration costs. Blood's total checksum varies with calibrated batch size."""

import json
import sys
from pathlib import Path


def regressions(before, after):
    if before["target"] != after["target"]:
        raise ValueError("Benchmarks require matching targets")
    current = {row["name"]: row for row in after["rows"]}
    if not before["rows"]:
        raise ValueError("Empty baseline")
    for row in before["rows"]:
        name = row["name"]
        if name not in current:
            yield f"{name} missing"
            continue
        # Allow scheduler noise in timings and fractional averages in cycling workloads.
        for metric, tolerance in (("median_ns", 0.20), ("allocs", 0.01), ("buffer_copies", 0)):
            old, new = row[metric], current[name][metric]
            if new > old * (1 + tolerance):
                yield f"{name} {metric} increased from {old:.2f} to {new:.2f}"


if __name__ == "__main__":
    issues = list(regressions(*(json.loads(Path(p).read_text()) for p in sys.argv[1:])))
    for issue in issues:
        print(issue, file=sys.stderr)
    sys.exit(bool(issues))
