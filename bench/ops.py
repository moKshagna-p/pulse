"""Expected console text, built independently of all four renderers."""

TABS = ["Production", "Staging", "Development"]
GROUPS = ["Gateway", "Payments", "Search", "Inventory", "Workers", "Analytics"]


def box(width, lines):
    edge = "─" * (width - 2)
    return [
        "╭" + edge + "╮",
        *["│" + s.ljust(width - 2) + "│" for s in lines],
        "╰" + edge + "╯",
    ]


def frames(size, keys):
    h, w = size
    tab = group = tick = 0
    help_open = False
    for key in [None, *keys]:
        if key == ord("?"):
            help_open = not help_open
        elif key == ord("t"):
            tab = (tab + 1) % len(TABS)
        elif key == ord("n"):
            tick += 1
        elif key in (ord("j"), ord("k")):
            group = (group + (1 if key == ord("j") else -1)) % len(GROUPS)

        header = "".join(
            (f"[{s}]" if i == tab else s).ljust(16) for i, s in enumerate(TABS)
        )
        n = tick * 7 + tab * 17 + group * 13
        cards = [
            box(w // 3, ["Throughput", f"{800 + n % 500} req/s"]),
            box(w // 3, ["P95 latency", f"{20 + n % 180} ms"]),
            box(w - 2 * (w // 3), ["Health", f"{n % 7} alerts"]),
        ]
        page = [header.rstrip(), *map("".join, zip(*cards))]
        side = [
            "Services",
            *(("> " if i == group else "  ") + s for i, s in enumerate(GROUPS)),
        ]
        side.extend([""] * (h - 8 - len(side)))
        table = [f"{'Instance':<{w - 46}}{'CPU':8}{'P95':8}State"]
        for i in range(1, h - 8):
            n = tick * 7 + tab * 11 + group * 23 + i * 13
            ms = n * 3 % 500
            name = f"{GROUPS[group]}-{i}"
            table.append(
                f"{name:<{w - 46}}{str(n % 101) + '%':8}{str(ms) + ' ms':8}{'SLOW' if ms >= 400 else 'OK'}"
            )
        page.extend(a + b for a, b in zip(box(20, side), box(w - 20, table)))
        page.append(
            f"Sample {tick}  |  t env   j/k group   n refresh   ? help   q quit"
        )
        if help_open:
            lines = [
                "Keyboard shortcuts",
                "t       Next environment",
                "j / k   Select service group",
                "n       Refresh sample",
                "?       Close help",
            ]
            x = (w - 36) // 2
            for y, line in enumerate(box(36, lines), (h - 7) // 2):
                page[y] = page[y][:x] + line + page[y][x + 36 :]
        yield key, page
