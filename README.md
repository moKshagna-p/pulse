# Pulse

Pulse is a terminal UI framework for [Blood](https://github.com/anomalyco/blood). Build an interface from rectangles and widgets, route input to focused controls, and update just the cells that changed. The repository includes a log viewer, interactive dashboards and a standalone checklist.

## Run your first app

Use Blood 0.0.19 on your PATH and an interactive terminal. The workspace includes a [dependency lockfile](package.lock). Run the commands from the repository root.

```sh
git clone https://github.com/moKshagna-p/pulse.git
cd pulse
blood check
blood run launch.main
```

Press **j** to select Build release, then **x** to check it. The counter advances to 1 / 4 and the progress bar fills one quarter. Click a row to toggle it or use the arrow keys and Space. Press **q** to quit. Changes last for the session.

The [complete app and its test](examples/launch/main.blood) fit in one file. To make it your own, edit the four labels in `checklist()`. To start another workspace member, copy [the package manifest](examples/launch/package.blood), change the package name, namespace and entry point together, and add its directory to [workspace.blood](workspace.blood). The local library lives in [lib](lib/package.blood).

## Explore the viewer

```sh
blood build viewer.main --release -o pulse
./pulse --help
./pulse --kit
```

| Command | Try this | Source |
| --- | --- | --- |
| `./pulse --kit` | Click a job, press **s** to sort, then resize below 60×12 to see the compact table. | [Job table](viewer/kit.blood) |
| `./pulse --ops` | At 64×16 or larger, press **t** to switch environments, **j/k** to select a group and **?** for help. | [Service console](viewer/ops.blood) |
| `./pulse --demo` | Type a project name, Tab to Build and press Enter. Esc quits. | [Build queue](viewer/demo.blood) |
| `./pulse --async` | Press **r** to count primes, **x** to interact during work and **c** to cancel. | [Background job](viewer/async.blood) |
| `./pulse --find lib/app.blood` | Type `register`, press Enter to open a match, then Esc to return or quit. | [Line picker](viewer/find.blood) |
| `./pulse --tasks README.md` | Treat each line as a task. **x** toggles it without writing to the file. | [Checklist](viewer/workloads.blood) |

Use **q** to exit the job table, console, background job or checklist. The dashboards use simulated data. For logs, run `./pulse FILE` and use **j/k**, **d/u** and **g/G** to scroll, page and jump. The `--fast` path substitutes `?` for each byte outside printable ASCII. Use `--mmap` only with files that will remain unchanged while open.

## How an update reaches the screen

The [launch example](examples/launch/main.blood) starts the event loop with `pulse.run(mut steps, draw, update)`.

1. **Draw** takes space from `f.area()` using `rows` and `cols`. Each call consumes up to the available space. Pass the remaining rectangle to the widget.
2. **Route input** with a stable, nonzero ID. The checklist uses ID 1 for both `draw` and `update`. Zero means no focus. Return `false` from the app's update callback to quit.
3. **Redraw** everything on a full pass, including after resize. Incremental passes retain cells but discard hit targets and cursor state. Draw interactive widgets on every pass so they register again. Clear an area before replacing longer text with shorter text. For a simpler full redraw loop, see `pulse.run_full` in [the app runtime](lib/app.blood).
4. **Test** with `pulse.Frame.new(width, height)`. Route events through `f.route`, call `begin_incremental()` before an update draw and compare against a fresh frame with `matches`. It checks styled cells, focus and ordered hit targets. [The job table test](viewer/kit.blood) also checks encoded terminal output.

## Verify and measure

```sh
blood test
bench/run.sh --verify
```

The second command uses Blood and `uv` on a Unix-like host. It checks the frozen workspace, runs optimized tests, builds the viewer, checks CLI usage and exercises compact and asynchronous views in a pseudoterminal. Run `blood check` after source changes to sync the workspace first.

See [performance comparisons and reproduction commands](bench/README.md) for CPU time, frame latency and output size across Pulse, Blood TUI, Ratatui and Bubble Tea. Compare the [Pulse filter CLI with bfzf](bench/README.md#pulse-vs-bfzf) using `bench/run.sh --bfzf`.

Some library components are adapted from Blood. See [the upstream license](lib/LICENSE-Blood) and attribution in the source files.
