"""Run bench/run.sh --pages to check every ASCII page in both directions."""
import errno
import os
import pty
import select
import signal
import statistics
import tempfile
import termios
import time

HEIGHT = 31
ROWS = 1_000_000
STEPS = (ROWS - 1) // HEIGHT


def row(i):
    return f"{i:07}  GET /v1/items  200  request={i:07}    124 ms\n".encode()


def fixture(log):
    log.writelines(row(i) for i in range(1, ROWS + 1))
    log.flush()
    stride = len(row(1))

    def page(top, height=HEIGHT, prefix=b"\x1b[H\x1b[2J"):
        log.seek(top * stride)
        rows = log.read(height * stride)
        return prefix + rows[:-1].replace(b"\n", b"\r\n")

    # The last page overlaps its predecessor, so upward stops have a different offset.
    last = ROWS - HEIGHT
    down, up = bytearray(), bytearray()
    full, tail = divmod(last, HEIGHT)
    for step in range(1, full + 1):
        down.extend(page(step * HEIGHT))
        up.extend(page(last - step * HEIGHT))
    if tail:
        n = str(tail) if tail > 1 else ""
        down.extend(page(ROWS - tail, tail, f"\x1b[H\x1b[{n}M\x1b[{HEIGHT - tail + 1}H".encode()))
        up.extend(page(0, tail, f"\x1b[H\x1b[{n}L".encode()))
    return page(0), down, up


def measure(path, first, down, up, batch):
    pid, fd = pty.fork()
    if not pid:
        termios.tcsetwinsize(0, (HEIGHT, 95))
        os.environ["TERM"] = "xterm-256color"
        os.execl("./pulse", "./pulse", "--fast", path)

    def receive():
        if not select.select([fd], [], [], 2)[0]:
            raise TimeoutError("Missing page output")
        data = os.read(fd, 65536)
        if not data:
            raise EOFError("Pulse exited before the final page")
        return data

    def traverse(key, expected):
        output = bytearray()
        start = time.perf_counter()
        for i in range(0, STEPS, batch):
            count = min(batch, STEPS - i)
            if os.write(fd, key * count) != count:
                raise IOError("Incomplete key batch")
            while len(output) < min((i + count) * len(first), len(expected)):
                output.extend(receive())
        elapsed = time.perf_counter() - start
        if output != expected:
            raise ValueError(f"Skipped or corrupted page for {key!r}, batch {batch}")
        return elapsed

    child = 0
    try:
        startup = bytearray()
        while not startup.endswith(first):
            startup.extend(receive())
        times = traverse(b"d", down), traverse(b"u", up)
        os.write(fd, b"q")
        # Drain terminal restoration before closing the PTY.
        try:
            while select.select([fd], [], [], 2)[0] and os.read(fd, 65536):
                pass
        except OSError as error:
            if error.errno != errno.EIO:
                raise
        deadline = time.monotonic() + 2
        while True:
            child, status = os.waitpid(pid, os.WNOHANG)
            if child:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError("Pulse failed to quit")
            time.sleep(0.001)
        if os.waitstatus_to_exitcode(status) != 0:
            raise RuntimeError("Pulse failed to quit cleanly")
        return times
    finally:
        os.close(fd)
        if not child:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)


if __name__ == "__main__":
    with tempfile.NamedTemporaryFile() as log:
        pages = fixture(log)
        results = {1: [], 32: []}
        for run in range(3):
            for batch in ((1, 32) if run % 2 == 0 else (32, 1)):
                results[batch].append(measure(log.name, *pages, batch))
        print(f"{ROWS:,} rows, {STEPS:,} verified page moves per direction, median of 3 runs")
        for batch, runs in results.items():
            for direction, times in zip(("down", "up"), zip(*runs)):
                elapsed = statistics.median(times)
                print(f"{batch:2} {'key' if batch == 1 else 'keys':4} per write  {direction:4}  "
                      f"{elapsed:.4f} s  {STEPS / elapsed:,.0f} pages/s")
