"""Time navigation until the selected entry's unique preview appears."""
import os
import re
import statistics
import struct
import tempfile
import zlib
from pathlib import Path


def color(index):
    return bytes(32 + 48 * (index // divisor % 5) for divisor in (1, 5, 25))


def png(index):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    # Patterned RGB image with two solid stripes for checking both renderers.
    header = struct.pack(">IIBBBBB", 1920, 1080, 8, 2, 0, 0, 0)
    stripe = color(index) * 480
    ramp = bytes(range(256)) * 13
    rows = []
    for y in range(1080):
        start = (y + index * 13) % 256
        rows.append(b"\0" + stripe + ramp[start:start + 2880] + stripe)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 1)) + chunk(b"IEND", b""))


def image_visible(screen, index, bounds, tolerance=0):
    # Pulse paints half-blocks, Yazi/Chafa paints truecolor spaces.
    top, bottom, glyph = bounds
    for y, x in ((top, 82), (top, 112), (bottom, 82), (bottom, 116)):
        cell = screen.buffer[y][x]
        if cell.data != glyph:
            return False
        if glyph == "▀":
            if cell.bg != cell.fg:
                return False
            value = cell.fg
        else:
            value = cell.fg if cell.reverse else cell.bg
            tolerance = 8
        if not re.fullmatch("[0-9a-fA-F]{6}", value):
            return False
        if any(abs(a - b) > tolerance for a, b in zip(bytes.fromhex(value), color(index))):
            return False
    return True


def frames(images, count, bounds):
    for key, indices in [(None, [0]), (ord("j"), range(1, 41)), (ord("k"), range(39, -1, -1))]:
        for index in indices:
            def visible(screen, i=index, startup=key is None):
                if startup:
                    rows = screen.display
                    if not re.search(rf"\b1/{count}\b", rows[0] + " " + rows[-1]):
                        return False
                if images:
                    return image_visible(screen, i, bounds)
                return any(f"preview-{i:05}" in row for row in screen.display)
            yield key, visible
    if count == 50000:
        # Verify the tail is accessible without mixing a long jump into key latency.
        yield ord("G"), lambda screen: any("preview-49999" in row for row in screen.display)


def terminal_env():
    for key in ("NO_COLOR", "TERM_PROGRAM", "KITTY_WINDOW_ID", "WEZTERM_PANE", "TMUX",
                "DISPLAY", "WAYLAND_DISPLAY", "XDG_SESSION_TYPE"):
        os.environ.pop(key, None)
    os.environ["COLORTERM"] = "truecolor"


def benchmark(measure, pulse, yazi, heavy=False):
    terminal_env()
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["YAZI_CONFIG_HOME"] = str(Path(tmp) / "config")
        cases = [("1080p PNGs", 41), ("text files", 50000)] if heavy else [
            ("text files", 1000), ("directories", 1000)]
        for kind, count in cases:
            root = Path(tmp) / kind
            root.mkdir()
            for i in range(count):
                if kind == "1080p PNGs":
                    (root / f"item-{i:05}.png").write_bytes(png(i))
                elif kind == "text files":
                    (root / f"item-{i:05}.txt").write_text(f"preview-{i:05}\n")
                else:
                    folder = root / f"item-{i:05}"
                    folder.mkdir()
                    (folder / f"preview-{i:05}").touch()
            compare(measure, pulse, yazi, root, count, kind == "1080p PNGs")


def compare(measure, pulse, yazi, root, count, images):
    apps = {"Pulse Files": pulse, "Yazi": yazi}
    results = {name: [] for name in apps}
    for run in range(5):
        for name in (reversed(apps) if run % 2 else apps):
            # At 120×30 Pulse centers 12 rows and Chafa top-aligns 13.
            bounds = (8, 19, "▀") if name == "Pulse Files" else (1, 13, " ")
            result = measure(apps[name], [str(root)], frames(images, count, bounds), 80, (30, 120),
                             answer_da=True, screen_target=True, startup_timeout=15)
            results[name].append(result)
    print(f"{count} {root.name}, 120x30, 40 down + 40 up, median of 5 runs")
    if images:
        print("Yazi uses Chafa. Latency includes helper time. App CPU and RSS exclude helpers.")
    for name, samples in results.items():
        cpu, _, size, rss, startup, _, _, _, _, median, p95 = map(statistics.median, zip(*samples))
        print(f"{name}: listing + first preview {startup:.2f} ms, preview p50/p95 {median:.0f}/{p95:.0f} µs, "
              f"app CPU {cpu:.0f} µs/key, output {size:.0f} B/key, app RSS {rss:.2f} MiB", flush=True)


def detailed_image(path, index):
    import random
    from PIL import Image

    # Seeded texture at three scales, with the same preview probes as --yazi-heavy.
    rng = random.Random(index)
    size = (1920, 1080)
    image = Image.new("RGB", size, tuple(color(index)))
    for scale in (48, 8, 1):
        w, h = (n // scale for n in size)
        layer = Image.frombytes("RGB", (w, h), rng.randbytes(w * h * 3)).resize(size)
        image = Image.blend(image, layer, 0.3)
    for x in (0, 1440):
        image.paste(tuple(color(index)), (x, 0, x + 480, 1080))
    image.save(path, quality=90, compress_level=1)


def source_files(root):
    return sorted(p for p in root.glob("*.blood") if not p.name.startswith(".") and not p.is_symlink() and p.is_file())


def source_markers(root):
    files = source_files(root)
    texts = [p.read_text() for p in files]
    markers = []
    for path, text in zip(files, texts):
        for line in text.splitlines()[:12]:
            marker = line[:28].strip()
            if len(marker) >= 8 and sum(marker in other for other in texts) == 1:
                markers.append(marker)
                break
        else:
            raise ValueError(f"No unique preview line for {path}")
    return markers


def burst_frames(count, burst, bounds, markers=None):
    def target(index):
        def visible(screen):
            rows = screen.display
            if not re.search(rf"\b{index + 1}/{count}\b", rows[0] + " " + rows[-1]):
                return False
            if bounds:
                return image_visible(screen, index, bounds, tolerance=8)
            marker = markers[index] if markers else f"preview-{index:06}"
            return any(marker in row[75:] for row in rows[1:-1])
        return visible

    yield None, target(0)
    for step in range(1, 5):
        yield b"j" * burst, target(step * burst)
    for step in reversed(range(4)):
        yield b"k" * burst, target(step * burst)
    if count > 100000:
        yield b"G", target(count - 1)


def benchmark_real(measure, pulse, yazi):
    terminal_env()
    print("120x30, median of 3 runs. Cold = new process and empty app cache, OS page cache retained.")
    print("Burst latency = one PTY write to final position + matching preview, including helpers.")
    print("Each run has 8 bursts, so nearest-rank p95 is the slowest burst.")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "viewer"
        source.mkdir()
        for path in source_files(Path(__file__).resolve().parents[1] / "viewer"):
            (source / path.name).write_bytes(path.read_bytes())
        markers = source_markers(source)
        images = Path(tmp) / "1080p JPEG + PNG"
        images.mkdir()
        for i in range(21):
            suffix = "jpg" if i % 2 == 0 else "png"
            detailed_image(images / f"item-{i:02}.{suffix}", i)
        large = Path(tmp) / "text files"
        large.mkdir()
        for i in range(100001):
            (large / f"item-{i:06}.txt").write_text(f"preview-{i:06}\n")

        apps = {"Pulse Files": pulse, "Yazi": yazi}
        for root, count, burst in [(images, 21, 5), (source, len(markers), (len(markers) - 1) // 4),
                                   (large, 100001, 32)]:
            results = {name: [] for name in apps}
            for run in range(3):
                for name in (reversed(apps) if run % 2 else apps):
                    bounds = None
                    if root == images:
                        bounds = (8, 19, "▀") if name == "Pulse Files" else (1, 13, " ")
                    events = burst_frames(count, burst, bounds, markers if root == source else None)
                    with tempfile.TemporaryDirectory(dir=tmp) as config:
                        cache = Path(config) / "cache"
                        (Path(config) / "yazi.toml").write_text(f'[preview]\ncache_dir = "{cache}"\n')
                        os.environ.update(YAZI_CONFIG_HOME=config, XDG_CACHE_HOME=str(cache))
                        results[name].append(measure(apps[name], [str(root)], events, 8, (30, 120),
                                                     answer_da=True, screen_target=True, startup_timeout=30))
            print(f"{count} {root.name}, 4 down + 4 up bursts of {burst} keys")
            for name, samples in results.items():
                startup, median, p95 = (statistics.median(s[i] for s in samples) for i in (4, 9, 10))
                print(f"{name}: cold listing + preview {startup:.2f} ms, "
                      f"burst p50/p95 {median / 1000:.2f}/{p95 / 1000:.2f} ms", flush=True)
