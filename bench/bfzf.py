# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Compare single-worker CLI filters on Blood's tui-stack path corpus."""

import hashlib
import io
import os
import subprocess
import tarfile
import tempfile
import time
from itertools import cycle, islice
from pathlib import Path
from statistics import median

REV = "2d107f137191b2c89b36998034017627a48fbf34"
SHA256 = "88f0c0931ad146f3a69553bf68cbabf00d6a386e125a72b071a2fbfedc264088"
UPSTREAM = ("instclose", "cli_verdict", "test", "compiler blood !test")
EXTRA = ("^apps/", "!test")


def prepare(work):
    cache = Path(os.getenv("XDG_CACHE_HOME", Path.home() / ".cache")) / "blood/pkgs/git"
    repos = (
        [os.environ["BLOOD_REPO"]]
        if "BLOOD_REPO" in os.environ
        else cache.glob("*.git")
    )
    for repo in repos:
        git = ["git", "-C", repo]
        probe = subprocess.run(
            [*git, "cat-file", "-e", REV], check=False, stderr=subprocess.DEVNULL
        )
        if probe.returncode == 0:
            break
    else:
        raise SystemExit(
            f"Run blood pkg fetch or set BLOOD_REPO to a Blood repo containing {REV}"
        )

    paths = subprocess.check_output([*git, "ls-tree", "-r", "--name-only", REV])
    corpus = b"".join(islice(cycle(paths.splitlines(keepends=True)), 100000))
    if hashlib.sha256(corpus).hexdigest() != SHA256:
        raise SystemExit("Unexpected tui-stack corpus hash")
    (work / "paths").write_bytes(corpus)

    # Archive each subtree so partial clones only fetch the packages we build.
    for package in ("apps/bfzf", "pkg/fuzzy", "pkg/verify"):
        source = subprocess.check_output([*git, "archive", f"{REV}:{package}"])
        with tarfile.open(fileobj=io.BytesIO(source)) as archive:
            archive.extractall(work / package, filter="data")
    (work / "workspace.blood").write_text(
        'Workspace { members: ["apps/bfzf", "pkg/fuzzy", "pkg/verify"] }\n'
    )
    subprocess.run(["blood", "check"], cwd=work, check=True)
    flags = ["--release", "--opt", "2", "--lto", "thin"]
    for directory, entry, name in [
        (work, "bfzf.main", "bfzf"),
        (Path.cwd(), "filter.main", "pulse"),
    ]:
        subprocess.run(
            ["blood", "--frozen", "build", entry, *flags, "-o", work / name],
            cwd=directory,
            check=True,
        )


def compare(work, query):
    times = {"bfzf": [], "pulse": []}
    expected = None
    output = work / "out"
    # Two warmups, then 24 pairs. Each executable goes first equally often.
    for i in range(26):
        for name in reversed(times) if i % 2 else times:
            with (work / "paths").open("rb") as src, output.open("wb") as dst:
                start = time.perf_counter_ns()
                result = subprocess.run(
                    [work / name, "-j", "1", "-f", query],
                    check=False,
                    stdin=src,
                    stdout=dst,
                )
                elapsed = (time.perf_counter_ns() - start) / 1e6
            actual = output.read_bytes()
            if expected is None:
                expected = actual
            if result.returncode != int(not actual) or actual != expected:
                raise SystemExit(
                    f"{name} failed or returned different ranked output for {query!r}"
                )
            if i >= 2:
                times[name].append(elapsed)
    bfzf, pulse = map(median, times.values())
    print(
        f"{query:22} {expected.count(b'\n'):7} {bfzf:10.3f} {pulse:10.3f} {100 * (pulse / bfzf - 1):+8.1f}%"
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        prepare(work)
        print("Query                  Matches    bfzf ms   Pulse ms   Δ time")
        for query in UPSTREAM:
            compare(work, query)
        print("Additional queries")
        for query in EXTRA:
            compare(work, query)
