# /// script
# requires-python = ">=3.11"
# dependencies = ["pyte==0.8.2", "psutil>=6,<8"]
# ///
"""Run with uv run bench/run.py from pulse/ after building the programs, or run bench/run.sh --blood for the paired comparison."""

import os, pty, select, statistics, sys, tempfile, termios, time
import psutil, pyte


# pyte 0.8.2 omits CSI S/T. Scroll the active margins, preserving the cursor.
class Screen(pyte.Screen):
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
rounds = 4 if ops_only else 6 if blood_only else 3
apps = (
    {"Pulse": "./pulse", "Blood tui": "bench/official/official"}
    if blood_only
    else {
        "Pulse": "./pulse",
        "Ratatui": "bench/rat/target/release/rat",
        "Bubble Tea": "bench/tea/tea",
    }
)


if ops_only:
    apps["Blood tui"] = "bench/official/official"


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


def checklist():
    selected = top = 0
    done = set()
    for key in [None, *((b"jjx" * 40) + (b"kkx" * 40))]:
        if key == 106:
            selected += 1
        if key == 107:
            selected -= 1
        if key == 120:
            done.symmetric_difference_update([selected])
        top = max(min(top, selected), selected - 22)
        page = ["Tasks | j/k move | x toggle | q quit (session only)"]
        for i in range(top, top + 23):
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


def measure(app, args, events, steps, size):
    started = time.perf_counter_ns()
    pid, fd = pty.fork()
    if not pid:
        termios.tcsetwinsize(0, size)
        os.environ["TERM"] = "xterm-256color"
        os.execl(app, app, *args)
    proc = psutil.Process(pid)
    screen = Screen(size[1], size[0])
    stream = Stream(screen)

    def cpu():
        t = proc.cpu_times()
        return t.user + t.system

    def frame(key, target):
        total = 0
        start = time.perf_counter_ns()
        if key is not None:
            os.write(fd, bytes([key]))
        while True:
            if not select.select([fd], [], [], 2)[0]:
                raise RuntimeError(
                    (
                        app,
                        key,
                        [(a, b) for a, b in zip(target, screen.display) if a != b.rstrip()][:2],
                        screen.display[:2],
                        screen.display[-1],
                        data[:200] if total else None,
                    )
                )
            data = os.read(fd, 65536)
            if not data:
                raise RuntimeError((app, screen.display[:2]))
            if not total:
                first = time.perf_counter_ns() - start
            total += len(data)
            stream.feed(data)
            if [s.rstrip() for s in screen.display] == target:
                return first / 1000, total

    try:
        _, startup_bytes = frame(*next(events))
        startup = (time.perf_counter_ns() - started) / 1e6
        delays, sizes = [], []
        before = cpu()
        for _ in range(steps):
            delay, size = frame(*next(events))
            delays.append(delay)
            sizes.append(size)
        cost = (cpu() - before) * 1e6 / steps
        for event in events:
            frame(*event)
        rss = proc.memory_info().rss / 2**20
        os.write(fd, b"q")
        while select.select([fd], [], [], 2)[0] and os.read(fd, 65536):
            pass
        if proc.wait(3) != 0:
            raise RuntimeError(f"{app} failed to quit cleanly")
        return cost, statistics.median(delays), statistics.mean(sizes), rss, startup, startup_bytes
    finally:
        os.close(fd)
        if proc.is_running():
            proc.kill()
            proc.wait(2)


def compare(title, args, events, steps, log=False, size=(24, 80)):
    programs = {name: (app, args) for name, app in apps.items()}
    if log and not blood_only:
        programs["Pulse mmap"] = ("./pulse", ["--mmap", *args])
        programs["Pulse ASCII"] = ("./pulse", ["--fast", *args])
    print(f"{title} ({size[1]}x{size[0]})", flush=True)
    results = {name: [] for name in programs}
    for run in range(rounds):
        names = list(programs)
        i = run % len(names)
        for name in names[i:] + names[:i]:
            results[name].append(measure(*programs[name], events(), steps, size))
    print(
        f"Median of {rounds} runs: CPU us/action, first output us (p50), bytes/action, final RSS MiB, startup to verified screen ms, startup bytes"
    )
    for name, runs in results.items():
        print(name, *(round(statistics.median(v), 2) for v in zip(*runs)), flush=True)

    if blood_only:
        pulse, official = results["Pulse"], results["Blood tui"]
        wins = sum(a[0] < b[0] for a, b in zip(pulse, official))
        print(f"Pulse lower CPU in {wins}/{rounds} pairs", flush=True)


if __name__ == "__main__":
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

    if blood_only or ops_only:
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
