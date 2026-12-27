"""Compare the time to see the selected file's changed line in a local repository."""
import os
import statistics
import subprocess
import tempfile
from pathlib import Path


def frames():
    for key, indices in [(None, [0]), (ord("j"), range(1, 41)), (ord("k"), range(39, -1, -1))]:
        for i in indices:
            def visible(rows, index=i):
                return (any(f"diff --git a/file-{index:03}.txt" in row for row in rows)
                        and any(f"replacement-{index:03}" in row for row in rows))
            yield key, visible


def verify_hunks():
    def shows(text):
        return lambda rows: any(text in row for row in rows)

    yield None, shows("hunk 1/2")
    yield ord("]"), shows("hunk 2/2")
    yield ord("a"), shows("Hunk staged")
    staged = subprocess.check_output(["git", "show", ":file-000.txt"])
    assert staged == b"context\noriginal\n" + b"same\n" * 16 + b"after\n"
    yield ord("a"), shows("Hunk unstaged")
    subprocess.run(["git", "diff", "--cached", "--exit-code"], check=True)


def benchmark(measure, pulse, lazygit):
    apps = {"Pulse": os.path.abspath(pulse), "Lazygit": lazygit}
    runs = {name: [] for name in apps}
    with tempfile.TemporaryDirectory(dir=".codex") as tmp:
        root = Path(tmp).resolve()
        repo = root / "repo"
        repo.mkdir()
        for key in list(os.environ):
            if key.startswith(("GIT_", "LG_", "LAZYGIT_")):
                del os.environ[key]
        os.environ.update(HOME=str(root), XDG_CONFIG_HOME=str(root), LG_CONFIG_FILE=str(root / "config.yml"),
                          GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        (root / "config.yml").write_text("gui:\n  showFileTree: false\ndisableStartupPopups: true\ngit:\n  autoFetch: false\nupdate:\n  method: never\n")

        def git(*args):
            subprocess.run(["git", *args], cwd=repo, check=True, timeout=10)

        git("init", "-q", "-b", "main")
        files = [repo / f"file-{i:03}.txt" for i in range(100)]
        for path in files:
            path.write_text("context\noriginal\n")
        git("add", ".")
        git("-c", "user.name=Bench", "-c", "user.email=bench@example.invalid", "commit", "-qm", "seed")
        for i, path in enumerate(files):
            path.write_text(f"context\nreplacement-{i:03}\n")
        cwd = os.getcwd()
        try:
            os.chdir(repo)
            for n in range(6):
                for name in list(apps)[::1 if n % 2 == 0 else -1]:
                    runs[name].append(measure(apps[name], [], frames(), 80, (36, 140)))
            # Check the index outside timed runs, against a file with two separate changes.
            files[0].write_text("context\noriginal\n" + "same\n" * 16 + "before\n")
            git("add", "file-000.txt")
            git("-c", "user.name=Bench", "-c", "user.email=bench@example.invalid", "commit", "-qm", "two hunks")
            edited = "context\nreplacement-000\n" + "same\n" * 16 + "after\n"
            files[0].write_text(edited)
            measure(apps["Pulse"], [], verify_hunks(), 3, (36, 140))
            assert files[0].read_text() == edited
        finally:
            os.chdir(cwd)
    print("100 tracked edits, 140x36, median of 6 alternating runs, 80 moves each")
    for name, results in runs.items():
        def median(i):
            return statistics.median(row[i] for row in results)
        print(f"{name}: first diff {median(4):.2f} ms, next diff p50 {median(9)/1000:.2f} ms, "
              f"p95 {median(10)/1000:.2f} ms, {median(2):.0f} bytes/move, client RSS {median(3):.2f} MiB")
