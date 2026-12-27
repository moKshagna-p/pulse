# /// script
# requires-python = ">=3.11"
# dependencies = ["pyte==0.8.2", "psutil>=6,<8"]
# ///
"""Run bench/run.sh [--yazi-real | --yazi-heavy | --yazi | --git | --fzf-native | --fzf-full | --fzf | --less | --outline [baseline] | --startup | --standard | --blood | --ops | --kit | --compact | --pages | --async | --releases [baseline]]."""

import errno, os, pty, select, statistics, sys, tempfile, termios, time
import psutil, pyte


# pyte 0.8.2 omits CSI S/T. Scroll the active margins, preserving the cursor.
class Screen(pyte.Screen):
    def report_device_status(self, mode, private=False):
        if not private:
            super().report_device_status(mode)

    def scroll_up(self, count=1):
        self.scroll(count, self.delete_lines)

    def scroll_down(self, count=1):
        self.scroll(count, self.insert_lines)

    def scroll(self, count, operation):
        x, y = self.cursor.x, self.cursor.y
        self.cursor.y = self.margins.top if self.margins else 0
        operation(count or 1)
        self.cursor.x, self.cursor.y = x, y


class Stream(pyte.ByteStream):
    csi = {**pyte.ByteStream.csi, "S": "scroll_up", "T": "scroll_down"}


kit_only = sys.argv[1:] == ["--kit"]
blood_only = kit_only or sys.argv[1:] == ["--blood"]
ops_only = sys.argv[1:] == ["--ops"]
startup_only = sys.argv[1:] == ["--startup"]
apps = {"Pulse": "./pulse", "Blood TUI": "bench/official/official"}
if not blood_only:
    apps["Ratatui"] = "bench/rat/target/release/rat"
    apps["Bubble Tea"] = "bench/tea/tea"


def row(i):
    return f"{i:06} INFO gateway request={i * 7919 % 1000000:06} path=/api/items/{i % 997:03} latency={i % 123:03}ms"


def logs(count, height=24):
    def page(top):
        return [row(i) for i in range(top, top + height)]

    top = 0
    yield None, page(top)
    for key in b"j" * 200 + b"k" * 200:
        top += 1 if key == 106 else -1
        yield key, page(top)
    for key, top in zip(
        b"Gkjg", [count - height, count - height - 1, count - height, 0]
    ):
        yield key, page(top)


def task(i):
    return f"Review change #{i + 1} in {('payments', 'search', 'gateway', 'inventory')[i % 4]}"


def checklist(height=24, keys=b"jjx" * 40 + b"kkx" * 40):
    selected = top = 0
    done = set()
    for key in [None, *keys]:
        if key == 106:
            selected += 1
        if key == 107:
            selected -= 1
        if key == 120:
            done.symmetric_difference_update([selected])
        top = max(min(top, selected), selected - height + 2)
        page = ["Tasks | j/k move | x toggle | q quit (session only)"]
        for i in range(top, top + height - 1):
            page.append(
                f"{'>' if i == selected else ' '} [{'x' if i in done else ' '}] {task(i)}"
            )
        yield key, page


def dashboard():
    for tick in range(201):
        page = [f"Service snapshot {tick} | n refresh | q quit (simulated)"]
        for i in range(23):
            cpu, ms = (tick * 7 + i * 13) % 101, (tick * 17 + i * 31) % 500
            page.append(
                f"api-{i}  CPU {cpu}%  p95 {ms}ms  {'SLOW' if ms >= 400 else 'OK'}"
            )
        yield ord("n") if tick else None, page


def measure(app, args, events, steps, size, releases=0, warmup=0, quit_key=b"q",
            stdin_path=None, expected_output=None, stdin_fd=None, answer_da=False, screen_target=False, startup_timeout=2):
    _, target = next(events)
    screen = Screen(size[1], size[0])
    stream = Stream(screen)
    started = time.perf_counter_ns()
    pid, fd = pty.fork()
    if not pid:
        termios.tcsetwinsize(0, size)
        os.environ["TERM"] = "xterm-256color"
        if stdin_fd is not None:
            os.dup2(stdin_fd, 0)
        elif stdin_path:
            os.dup2(os.open(stdin_path, os.O_RDONLY), 0)
        os.execl(app, app, *args)
    proc = psutil.Process(pid)

    def cpu():
        t = proc.cpu_times()
        return t.user + t.system

    def matches(target):
        if screen_target:
            return target(screen)
        rows = [s.rstrip() for s in screen.display]
        return target(rows) if callable(target) else rows == target

    def frame(key, target):
        total = 0
        for _ in range(releases):
            os.write(fd, b"\x1b[<0;1;1m")
            time.sleep(0.00025)
        start = time.perf_counter_ns()
        if key is not None:
            os.write(fd, key if isinstance(key, bytes) else bytes([key]))
        while True:
            if not select.select([fd], [], [], 2)[0]:
                raise RuntimeError(
                    (
                        app,
                        key,
                        screen.display[:12] if callable(target) else
                        [(a, b) for a, b in zip(target, screen.display) if a != b.rstrip()][:2],
                        screen.display[:2],
                        screen.display[-1],
                        data[:200] if total else None,
                    )
                )
            data = os.read(fd, 65536)
            if not data:
                raise RuntimeError((app, screen.display[:2]))
            received = time.perf_counter_ns() - start
            if not total:
                first = received
            # Drain queued chunks before emulator work delays the next read.
            chunks = [(received, data)]
            quiet = 0.025 if screen_target and isinstance(key, bytes) and len(key) > 1 else 0.0002
            while select.select([fd], [], [], quiet)[0]:
                data = os.read(fd, 65536)
                if not data:
                    raise EOFError(f"{app} exited during frame")
                received = time.perf_counter_ns() - start
                chunks.append((received, data))
            visible = None
            for received, data in chunks:
                total += len(data)
                stream.feed(data)
                if screen_target and not matches(target):
                    visible = None
                elif callable(target) and visible is None and (screen_target or matches(target)):
                    visible = received
            if visible is not None or matches(target):
                return first / 1000, total, (visible or received) / 1000

    try:
        # Timestamp PTY reads before replay. Exclude the quiet interval and pyte.
        startup = None
        startup_bytes = 0
        da_tail = b""
        deadline = time.monotonic() + startup_timeout
        while startup is None:
            chunks = []
            while time.monotonic() < deadline:
                if not select.select([fd], [], [], 0.025)[0]:
                    break
                data = os.read(fd, 65536)
                if not data:
                    raise RuntimeError(f"{app} exited during startup")
                chunks.append((time.perf_counter_ns(), data))
                if answer_da:
                    probe = da_tail + data
                    if b"\x1b[0c" in probe:
                        os.write(fd, b"\x1b[?1;2c")
                    da_tail = probe[-3:]
            for received, data in chunks:
                stream.feed(data)
                startup_bytes += len(data)
                if matches(target):
                    if startup is None:
                        startup = (received - started) / 1e6
                else:
                    startup = None
            if startup is None and time.monotonic() >= deadline:
                raise RuntimeError((app, "incomplete startup screen", screen.display[:2]))
        initial_rss = proc.memory_info().rss / 2**20
        delays, sizes, frames = [], [], []
        for _ in range(warmup):
            frame(*next(events))
        before = cpu()
        for _ in range(steps):
            delay, size, complete = frame(*next(events))
            delays.append(delay)
            sizes.append(size)
            frames.append(complete)
        cost = (cpu() - before) * 1e6 / steps if steps else 0
        for event in events:
            frame(*event)
        rss = proc.memory_info().rss / 2**20
        tail = bytearray()
        os.write(fd, quit_key)
        while select.select([fd], [], [], 2)[0]:
            try:
                data = os.read(fd, 65536)
                if not data:
                    break
                tail.extend(data)
            except OSError as exc:
                # Linux reports EIO when the PTY slave closes after quit.
                if sys.platform != "linux" or exc.errno != errno.EIO:
                    raise
                break
        deadline = time.monotonic() + 3
        while True:
            child, status, usage = os.wait4(pid, os.WNOHANG)
            if child:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError(f"{app} failed to quit")
            time.sleep(0.001)
        if os.waitstatus_to_exitcode(status) != 0:
            raise RuntimeError(f"{app} failed to quit cleanly")
        if expected_output is not None:
            import re
            # Both pickers leave the alternate screen before printing their selection.
            output = re.sub(rb"\x1b\[[0-?]*[ -/]*[@-~]", b"", tail.rpartition(b"\x1b[?1049l")[2])
            if output != expected_output:
                raise ValueError((app, "unexpected selection", output[:200], expected_output[:200]))
        # Darwin reports bytes, Linux reports KiB. Includes loading and shutdown.
        peak = usage.ru_maxrss / (2**20 if sys.platform == "darwin" else 1024)
        if not steps:
            return startup, startup_bytes, initial_rss, peak
        assert all(first <= complete for first, complete in zip(delays, frames))
        p95 = (95 * steps - 1) // 100
        return (cost, statistics.median(delays), statistics.mean(sizes), rss,
                startup, startup_bytes, initial_rss, peak, sorted(delays)[p95],
                statistics.median(frames), sorted(frames)[p95])
    finally:
        os.close(fd)
        if proc.is_running():
            proc.kill()
            proc.wait(2)


def compare(title, args, events, steps, log=False, size=(24, 80), programs=None):
    if programs is None:
        programs = {name: (app, args) for name, app in apps.items()}
    if log and not blood_only:
        programs["Pulse mmap"] = ("./pulse", ["--mmap", *args])
        programs["Pulse ASCII"] = ("./pulse", ["--fast", *args])
    # Rotate each program through every starting position.
    rounds = 6 if len(programs) == 2 else len(programs)
    if startup_only:
        rounds = 16
    print(f"{title} ({size[1]}x{size[0]})", flush=True)
    results = {name: [] for name in programs}
    for run in range(rounds):
        names = list(programs)
        i = run % len(names)
        for name in names[i:] + names[:i]:
            results[name].append(measure(*programs[name], events(), steps, size))
    if startup_only:
        print(f"Median of {rounds} launches: fork to first complete PTY frame ms, "
              "startup bytes, initial RSS MiB, peak RSS MiB")
    else:
        print(f"Median of {rounds} runs: CPU us/action, first output us (p50), "
              "bytes/action, final RSS MiB, fork to first complete PTY frame ms, "
              "startup bytes, initial RSS MiB, peak RSS MiB, first output us (p95), "
              "complete PTY frame us (p50, p95)")
    for name, runs in results.items():
        print(name, *(round(statistics.median(v), 2) for v in zip(*runs)), flush=True)

    if blood_only:
        pulse, official = results["Pulse"], results["Blood TUI"]
        wins = sum(a[0] < b[0] for a, b in zip(pulse, official))
        print(f"Pulse lower CPU in {wins}/{rounds} pairs", flush=True)


def pager_frames(keys, count, height):
    top = 0
    half = (height + 1) // 2
    delta = dict(j=1, k=-1, f=height, b=-height, d=half, u=-half)
    for key in [None, *keys]:
        if key == ord("G"):
            top = count - height
        elif key == ord("g"):
            top = 0
        elif key is not None:
            top += delta[chr(key)]
        assert 0 <= top <= count - height
        yield key, [f"{i+1:7} {row(i)}" for i in range(top, top + height)] + [":"]


if __name__ == "__main__":
    if sys.argv[1:] == ["--logs"]:
        def follow_frames(file):
            yield None, ["two", "three", "four"]
            file.write("five\n")
            file.flush()
            yield None, ["three", "four", "five"]
            yield ord("g"), ["one", "two", "three"]
            file.seek(0)
            file.truncate()
            file.write("replacement\n")
            file.flush()
            yield None, ["replacement", "", ""]

            with tempfile.NamedTemporaryFile(mode="w", dir=os.path.dirname(file.name), delete=False) as replacement:
                replacement.write("after rotation\n")
            os.replace(replacement.name, file.name)
            yield None, ["after rotation", "", ""]

        def pipe_frames(writer):
            os.write(writer, b"one\npar")
            yield None, ["one", "par", ""]
            os.write(writer, b"tial\nthree\n")
            yield None, ["one", "partial", "three"]
            os.write(writer, b"four\n")
            yield None, ["partial", "three", "four"]
            yield ord("g"), ["one", "partial", "three"]
            yield ord("G"), ["partial", "three", "four"]

        reader, writer = os.pipe()
        try:
            measure("./pulse", ["-"], pipe_frames(writer), 0, (3, 40), stdin_fd=reader)
        finally:
            os.close(reader)
            os.close(writer)

        with tempfile.NamedTemporaryFile(mode="w") as fixture:
            fixture.write("one\ntwo\nthree\nfour\n")
            fixture.flush()
            frames = iter([(None, ["one", "two", "three"]),
                           (ord("f"), ["one", "two", "Filter:   [0]"]),
                           (ord("w"), ["two", "", "Filter: w  [1]"])])
            measure("./pulse", ["-"], frames, 0, (3, 40), stdin_path=fixture.name, quit_key=b"\x03")
            measure("./pulse", ["--follow", fixture.name], follow_frames(fixture), 0, (3, 40))
        print("Verified open pipe, stdin filtering, follow, scrolling, truncation and rotation")
        sys.exit(0)

    if sys.argv[1:2] == ["--yazi-real"]:
        from files import benchmark_real
        benchmark_real(measure, *sys.argv[2:])
        sys.exit(0)
    if sys.argv[1:2] in (["--yazi"], ["--yazi-heavy"]):
        from files import benchmark
        benchmark(measure, *sys.argv[2:], heavy=sys.argv[1] == "--yazi-heavy")
        sys.exit(0)
    if sys.argv[1:2] == ["--git"]:
        from git_client import benchmark
        benchmark(measure, *sys.argv[2:])
        sys.exit(0)
    if sys.argv[1:2] in (["--fzf"], ["--fzf-full"], ["--fzf-native"]):
        from finder import benchmark
        benchmark(measure, *sys.argv[2:], native=sys.argv[1] == "--fzf-native")
        sys.exit(0)

    if sys.argv[1:2] == ["--less"]:
        import shutil
        less = shutil.which("less")
        if not less:
            sys.exit("Install less to run this comparison")
        for name in list(os.environ):
            if name.startswith("LESS"):
                del os.environ[name]
        os.environ["LESSHISTFILE"] = "-"
        count = 100_000
        with tempfile.NamedTemporaryFile(mode="w") as fixture:
            fixture.writelines(row(i) + "\n" for i in range(count))
            fixture.flush()
            programs = {"Pulse": (sys.argv[2], [fixture.name]),
                        "less": (less, ["-N", "-S", "-Ps:", fixture.name])}
            for title, keys in [("Lines", b"j" * 100 + b"k" * 100),
                                ("Pages", b"f" * 50 + b"b" * 50),
                                ("Half pages", b"d" * 50 + b"u" * 50),
                                ("First jump to end", b"G"),
                                ("Repeated jumps", b"Gg" * 10)]:
                compare(title, [], lambda: pager_frames(keys, count, 23),
                        len(keys), programs=programs)
        sys.exit(0)

    if sys.argv[1:2] == ["--outline"]:
        with open("lib/app.blood") as source:
            text = source.read()
        lines = text.splitlines()
        declarations = [line for line in lines if line.startswith(
            ("pub struct ", "struct ", "fn ", "pub fn ", "priv fn ", "test ",
             "impl ", "enum ", "pub enum ", "trait ", "pub trait "))]
        copies = 256
        warmup, steps = 20, 120

        def search_frames(rows):
            def page(query):
                matches = [line for line in rows if query in line]
                count = len(matches) * copies
                body = [((">>" if i == 0 else "  ") + line)[:80].rstrip()
                        for i, line in enumerate((matches * 6)[:6])]
                return ["> " + (query or "Type to filter"), *body,
                        f"{count} matches   ↑↓ select   Enter open   Esc quit"]

            initial, filtered = page(""), page("F")
            yield None, initial
            for _ in range((warmup + steps) // 2):
                yield ord("F"), filtered
                yield 127, initial
            yield ord("F"), filtered
            start = lines.index(next(line for line in rows if "F" in line))
            yield 13, [line[:80].rstrip() for line in lines[start:start + 8]]

        with tempfile.NamedTemporaryFile(mode="w") as fixture:
            fixture.write(text * copies)
            fixture.flush()
            cases = [(app, "--find", lines) for app in ["./pulse", *sys.argv[2:]]]
            cases.append(("./pulse", "--outline", declarations))
            # Repeat complete rotations so each binary gets every starting position.
            for round_id in range(3 * len(cases)):
                offset = round_id % len(cases)
                for app, mode, rows in cases[offset:] + cases[:offset]:
                    run = measure(app, [mode, fixture.name], search_frames(rows), steps,
                                  (8, 80), warmup=warmup, quit_key=b"\x03")
                    print(app, mode, "CPU us/action, startup ms, frame p95 us",
                          *(round(run[i], 2) for i in (0, 4, -1)))
        sys.exit(0)

    if sys.argv[1:] == ["--compact"]:
        from kit import compact_frames

        keys = b"Gngn" * 30
        runs = [measure("./pulse", ["--kit"], compact_frames(keys), len(keys), (8, 26))
                for _ in range(6)]
        print("Compact jobs (26x8), median of 6 runs: CPU us/action, bytes/action, "
              "verified frame us (p50, p95)",
              *(round(statistics.median(run[i] for run in runs), 2) for i in (0, 2, -2, -1)))
        sys.exit(0)

    if sys.argv[1:] == ["--async"]:
        def async_frames(active):
            def page(status, taps):
                return ["Primes below 1000000 | r run | c cancel | x tap | q quit",
                        f"{status} | taps {taps}"] + [""] * 22

            yield None, page("Ready", 0)
            if active:
                yield ord("r"), page("Running", 0)
            for taps in range(1, 33):
                yield ord("x"), page("Running" if active else "Ready", taps)
            if active:
                yield ord("c"), page("Cancelled", taps)
                yield ord("r"), page("Running", taps)
                yield None, page("78498 primes", taps)
                yield ord("r"), page("Running", taps)

        samples = {False: [], True: []}
        for i in range(6):
            for active in (samples if i % 2 else reversed(samples)):
                samples[active].append(measure("./pulse", ["--async"], async_frames(active),
                                               32, (24, 80), warmup=int(active)))
        for active, runs in samples.items():
            print("Working" if active else "Idle", "verified frame us (p50, p95)",
                  *(round(statistics.median(col), 2) for col in list(zip(*runs))[-2:]))
        sys.exit(0)

    if sys.argv[1:2] == ["--releases"]:
        from itertools import islice

        programs = ["./pulse", *sys.argv[2:]]
        samples = {app: [] for app in programs}
        for run in range(6):
            for app in (programs if run % 2 == 0 else reversed(programs)):
                # One refresh verifies that ignored input left the dashboard responsive.
                events = ((key, page + [""] * 26) for key, page in islice(dashboard(), 2))
                cpu = measure(app, ["--services"], events, 1, (50, 200), releases=1000)[0]
                samples[app].append(round(cpu / 1000, 3))
        for app, times in samples.items():
            print(f"{app} CPU ms per 1,000 releases + refresh, median of 6: "
                  f"{statistics.median(times):.3f}  runs: {times}")
        sys.exit(0)

    if startup_only or sys.argv[1:] == ["--standard"]:
        # Match upstream dimensions and item counts, measuring real PTY interactions.
        cases = [(64, 50, 200), (2048, 50, 200), (16384, 50, 200)]
        cases.append((100_000, 50, 200) if startup_only else (16384, 55, 220))
        keys = b"" if startup_only else (b"j" * 40 + b"k" * 40) * 2
        title = "Startup" if startup_only else "Two-row selection"
        for count, height, width in cases:
            with tempfile.NamedTemporaryFile(mode="w") as tasks:
                tasks.writelines(task(i) + "\n" for i in range(count))
                tasks.flush()
                compare(f"{title}, {count:,} items", ["--tasks", tasks.name],
                        lambda: checklist(height, keys), len(keys), size=(height, width))
        if startup_only:
            sys.exit(0)
        for count in (100_000, 1_000_000):
            with tempfile.NamedTemporaryFile(mode="w") as log:
                log.writelines(row(i) + "\n" for i in range(count))
                log.flush()
                compare(f"Scroll, {count:,} rows", [log.name], lambda: logs(count, 55),
                        400, log=True, size=(55, 220))
        sys.exit(0)

    if kit_only:
        from kit import frames

        for size in [(24, 80), (50, 200)]:
            for title, keys in [
                ("Job table navigation", b"j" * 60 + b"k" * 60),
                ("Refresh, tabs and sort", b"nnts" * 30),
                ("Confirmation dialog", b"r" * 120),
            ]:
                compare(title, ["--kit"], lambda: frames(size, keys), len(keys), size=size)
        sys.exit(0)

    from ops import frames

    for size in [(24, 80), (50, 200)]:
        keys = b"njtnk??n" * 15
        compare(
            "Nested console",
            ["--ops"],
            lambda: frames(size, keys),
            len(keys),
            size=size,
        )
    compare("Help overlay", ["--ops"], lambda: frames((24, 80), b"?" * 120), 120)

    if ops_only:
        sys.exit(0)

    with tempfile.NamedTemporaryFile(mode="w") as tasks:
        tasks.writelines(task(i) + "\n" for i in range(10000))
        tasks.flush()
        compare("Checklist", ["--tasks", tasks.name], checklist, 240)
    compare("Service dashboard", ["--services"], dashboard, 200)
    for count in (100_000, 1_000_000):
        with tempfile.NamedTemporaryFile(mode="w") as log:
            log.writelines(row(i) + "\n" for i in range(count))
            log.flush()
            compare(
                f"{count:,} rows, {log.tell():,} bytes",
                [log.name],
                lambda: logs(count),
                400,
                True,
            )
            if blood_only and count == 1_000_000:
                compare(
                    "1,000,000 rows",
                    [log.name],
                    lambda: logs(count, 50),
                    400,
                    log=True,
                    size=(50, 200),
                )
