"""Replay the same visible search, selection and preview states on both renderers."""
import os
import re
import shutil
import statistics
import subprocess
import tempfile


def workload(rows, keys, height, rank=None, preview=False):
    query = ""
    cursor = top = 0
    marked = []
    matches = range(len(rows))
    frames = []
    for key in [None, *keys]:
        if key in (9, 14, 16):  # Tab, Ctrl-N, Ctrl-P
            if key == 9:
                index = matches[cursor]
                if index in marked:
                    marked.remove(index)
                else:
                    marked.append(index)
            cursor = min(len(matches) - 1, max(0, cursor + (-1 if key == 16 else 1)))
        elif key is not None:
            query = query[:-1] if key == 127 else query + chr(key)
            if rank:
                matches = rank(query)
            else:
                pattern = re.compile(".*".join(map(re.escape, query)))
                matches = [i for i, row in enumerate(rows) if pattern.search(row)]
            cursor = max(0, min(cursor, len(matches) - 1))
        top = max(0, min(max(min(top, cursor), cursor - height + 1), len(matches) - height))
        page = [("> " + query).rstrip(), f"  {len(matches)}/{len(rows)} ({len(marked)})"]
        for i, index in enumerate(matches[top:top + height], top):
            page.append((">" if i == cursor else " ") + ("+" if index in marked else " ") + rows[index])
        if preview:
            page[0] = page[0].ljust(60) + rows[matches[cursor]]
        frames.append((key, page + [""] * (height + 2 - len(page))))
    output = "".join(rows[i] + "\r\n" for i in marked or [matches[cursor]])
    return frames, output.encode()


def verify_native(measure, pulse, upstream, options):
    cases = [
        (["--algo=v1", "-f", "ab"], b"axAb ab\na-b\nAb\nzab\n"),
        (["--filter", "!bad"], b"aaaaa\nb\nccc\nBAD\n"),
        (["--read0", "--print0", "-f", "x"], b"x\ny\0x\0"),
        (["--header-lines=1", "-d:", "--with-nth=2", "--accept-nth=1", "-f", "red"],
         b"id:color\n1:red\n2:blue\n"),
        (["-f", "missing"], b"hello\nworld\n"),
    ]
    for args, data in cases:
        results = []
        for app in (pulse, upstream):
            run = subprocess.run([app, *args], input=data, capture_output=True, timeout=5)
            results.append((run.returncode, run.stdout))
        if results[0] != results[1] or results[1][0] not in (0, 1):
            raise ValueError((args, results))

    # Keep the producer open through acceptance, splitting a UTF-8 scalar across writes.
    reader, writer = os.pipe()
    try:
        def frames():
            os.write(writer, b"alpha\n\xc3")
            yield None, [">", "  1/1 (0)", "> alpha", ""]
            os.write(writer, b"\xa9cho\nunfinished")
            yield None, [">", "  2/2 (0)", "> alpha", "  écho"]
            yield 14, [">", "  2/2 (0)", "  alpha", "> écho"]

        measure(pulse, options, frames(), 0, (4, 40), stdin_fd=reader,
                quit_key=b"\r", expected_output="écho\r\n".encode())
    finally:
        os.close(reader)
        os.close(writer)


def benchmark(measure, pulse, upstream=None, native=False):
    fzf = upstream or shutil.which("fzf")
    if not fzf:
        raise SystemExit("Install fzf to run this comparison")
    for name in ("FZF_DEFAULT_OPTS", "FZF_DEFAULT_OPTS_FILE"):
        os.environ.pop(name, None)
    options = ["--reverse", "--multi",
               "--scroll-off=0", "--no-unicode", "--no-separator", "--no-scrollbar", "--pointer=>", "--marker=+"]
    if native:
        verify_native(measure, pulse, fzf, options)
    if not upstream:
        options += ["--sync", "+s", "+x", "+i", "--literal"]
    services = ["gateway", "payments", "search", "inventory", "auth", "metrics"]
    rows = [f"src/{services[i % 6]}/shard-{i:05}/handler_{i % 97:02}_test.go" for i in range(50_000)]
    search = b"".join(q + b"\x7f" * len(q) for q in (b"pym49", b"gwy73", b"inv25", b"srh86", b"mtc03", b"ath91"))
    select = b"\t" + b"\x0e" * 40 + b"\t" + b"\x10" * 42 + b"pym\t" + b"\x7f" * 3
    with tempfile.NamedTemporaryFile(mode="w") as fixture:
        fixture.writelines(row + "\n" for row in rows)
        fixture.flush()
        # Compute ranked results with the upstream CLI before timing either TUI.
        indices = {row: i for i, row in enumerate(rows)}
        cache = {"": range(len(rows))}

        def rank(query):
            if query not in cache:
                with open(fixture.name) as source:
                    result = subprocess.run([fzf, "--filter", query], stdin=source,
                                            capture_output=True, text=True)
                if result.returncode not in (0, 1):
                    raise RuntimeError(result.stderr)
                cache[query] = [indices[line] for line in result.stdout.splitlines()]
            return cache[query]

        cases = [("Fuzzy search", search), ("Scroll and select", select)]
        if upstream:
            cases.append(("Live preview", b"\x0e" * 24 + b"\x10" * 24))
        for label, keys in cases:
            preview = label == "Live preview"
            width = 120 if preview else 80
            args = options + (["--preview", "echo {}", "--preview-window", "right:60:noborder"] if preview else [])
            apps = [(pulse, args, fixture.name), (fzf, args, fixture.name)]
            frames, output = workload(rows, keys, 22, rank if upstream else None, preview)
            print(f"{label}, {len(rows)} paths, {len(keys)} actions, {width}x24, median of 6 runs", flush=True)
            results = {pulse: [], fzf: []}
            for run in range(6):
                for app, args, stdin in apps[::1 if run % 2 == 0 else -1]:
                    results[app].append(measure(app, args, iter(frames), len(keys), (24, width),
                                                quit_key=b"\r", stdin_path=stdin, expected_output=output))
            print("CPU us/action, bytes/action, RSS MiB, startup ms, complete frame us (p50, p95)")
            for app, runs in results.items():
                print("Pulse" if app == pulse else "fzf", *(round(statistics.median(r[i] for r in runs), 2)
                                               for i in (0, 2, 3, 4, 9, 10)), flush=True)
