"""Expected terminal text for the two job consoles."""


def frames(size, keys):
    h, w = size
    visible = h - 7
    row = top = tick = 0
    archive = dialog = False
    desc = None
    for key in [None, *keys]:
        if key == ord("j"):
            row += 1
        elif key == ord("k"):
            row -= 1
        elif key == ord("s"):
            desc = not desc
        elif key == ord("t"):
            archive = not archive
        elif key == ord("n"):
            tick += 1
        elif key == ord("r"):
            dialog = not dialog
        top = max(row - visible + 1, min(top, row))
        spinner = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"[tick % 10]

        def cells(job, time, state):
            return f"│ {job:<18} {time:<12} {state}".ljust(w - 1) + "│"

        page = [
            " Jobs  Archive" if archive else "  Jobs  Archive",
            f" {spinner}  Sample {tick}",
            "╭" + "─" * (w - 2) + "╮",
            cells("Job", {None: "Time", True: "Time ↓", False: "Time ↑"}[desc], "State"),
        ]
        for i in range(top, top + visible):
            idx = 999 - i if desc else i
            state = "Archived" if archive else "Running" if idx % 3 else "Ready"
            page.append(cells(f"job-{idx}", f"{idx + tick} ms", state))
        page.extend([
            "╰" + "─" * (w - 2) + "╯",
            " j/k move  s sort  t tab  n refresh  r reset  q quit",
            f" Row {row + 1} / 1000".ljust(w - 6) + "Local",
        ])
        if dialog:
            x, y = (w - 44) // 2, (h - 11) // 2
            lines = ["", "Reset", "", "─" * 40, "", "Reset this view?", "",
                     " Cancel    OK ".rjust(40), ""]
            box = ["╭" + "─" * 42 + "╮", *(f"│ {s:<40} │" for s in lines), "╰" + "─" * 42 + "╯"]
            for j, line in enumerate(box, y):
                page[j] = page[j][:x] + line + page[j][x + 44:]
        yield key, page


def compact_frames(keys):
    """26x8 job console with seven rows and a single-cell scroll thumb."""
    top = tick = 0
    for key in [None, *keys]:
        if key == ord("G"):
            top = 993
        elif key == ord("g"):
            top = 0
        elif key == ord("n"):
            tick += 1
        else:
            assert key is None
        page = [f" Jobs{f'↑ {tick}':>20}"]
        for i in range(top, top + 7):
            state = "Ready" if i % 3 == 0 else "Running"
            thumb = "█" if i in (0, 999) else "░"
            job, elapsed = f"job-{i}", f"{i + tick} ms"
            page.append(f"{job:<7} {elapsed:<8} {state:<8}{thumb}")
        yield key, page
