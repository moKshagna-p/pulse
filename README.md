<h1><img src="assets/pulse.svg" alt="Pulse" width="480"></h1>

Pulse is a terminal UI framework for [Blood](https://github.com/anomalyco/blood). Build an interface from rectangles and widgets, route input to focused controls, and update just the cells that changed. The repository includes a log viewer, interactive dashboards and a standalone checklist.

## How it compares

<p>
  <img src="assets/bench-latency.svg" width="49%" alt="Frame latency, p95 from keypress to finished frame: Pulse 93 µs, Blood TUI 118 µs, Ratatui 283 µs, Bubble Tea 6.3 ms">
  <img src="assets/bench-cpu.svg" width="49%" alt="CPU time, spent on each keypress: Pulse 48 µs, Blood TUI 81 µs, Ratatui 252 µs, Bubble Tea 801 µs">
  <img src="assets/bench-output.svg" width="49%" alt="Terminal output, written for each keypress: Pulse 760 B, Blood TUI 803 B, Ratatui 1,251 B, Bubble Tea 899 B">
  <img src="assets/bench-memory.svg" width="49%" alt="Memory, resident after the run: Pulse 3.05 MiB, Blood TUI 3.01 MiB, Ratatui 3.70 MiB, Bubble Tea 16.65 MiB">
</p>

The same service dashboard built in each framework, at 200×50 on an Apple M3. Fewer cells is better. Blood TUI and Ratatui draw this dashboard's first frame sooner than Pulse. Bubble Tea's latency includes its 120 FPS frame pacing.

### fzf, rebuilt on Pulse

<p>
  <img src="assets/fzf-startup.svg" width="49%" alt="Startup, launch to first screen, 50,000 paths: Pulse 6.0 ms, fzf 21.2 ms">
  <img src="assets/fzf-scroll.svg" width="49%" alt="Scrolling, p95 from keypress to finished frame: Pulse 31 µs, fzf 298 µs">
  <img src="assets/fzf-memory.svg" width="49%" alt="Memory, resident after 60 search keypresses: Pulse 18.2 MiB, fzf 44.4 MiB">
  <img src="assets/fzf-typing.svg" width="49%" alt="Typing a search, p95 from keypress to finished frame: Pulse 1.2 ms, fzf 2.8 ms">
  <img src="assets/fzf-search.svg" width="49%" alt="Search speed, fzf’s own benchmark: --filter abc --bench 10s: Pulse 0.67 ms, fzf 0.87 ms">
</p>

The [finder example](examples/finder/main.blood) ports [fzf](https://github.com/junegunn/fzf) to Blood and Pulse. These cards compare it with fzf 0.71.0. The first four use 50,000 paths, and the last runs the [benchmark command from fzf's manual](bench/README.md#scan-speed-with---bench) on the macOS word list. Both had to show the same ranked results, screens and selections. fzf uses less CPU when scrolling and previewing.

```sh
blood build finder.main --release -o examples/fzf/bin/native
git ls-files | examples/fzf/bin/native
```

See [every result and how to reproduce it](bench/README.md).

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

## Build a small control

Run `blood run volume.main` to try the [volume example](examples/volume/main.blood). It starts at 50%. Press Right to reach 55%, use Home or End to jump to a limit, or drag the handle. Resize the terminal to see the key hints wrap. Press **q** to quit. This example changes only its own display.

The slider and its update handler share ID 1. Change the second argument of `pulse.Slider.new(50, 5)` to set the keyboard step. The [layout helper](lib/layout.blood) also works for custom controls. Start with `let flow = body.flow(2)`, then call `flow.take(width)` for each item in terminal cells. An oversized item gets a clipped row. A zero-height result means the parent is full.

## Start a standalone project

From the repository root, choose a directory that does not exist yet.

```sh
tools/new.sh ../my-pulse-app
cd ../my-pulse-app
blood check
blood test
blood run launch.main
```

The [generator](tools/new.sh) copies the library and the launch app into a new workspace and locks dependencies. Edit `app/main.blood` there. The library copy is independent of this checkout.

## Explore the viewer

```sh
blood build viewer.main --release -o pulse
./pulse --help
./pulse --kit
```

| Command | Try this | Source |
| --- | --- | --- |
| `./pulse --gallery` | Use **j/k** to select Tree, Tab to focus it and Left/Right to collapse or expand branches. | [Gallery](viewer/gallery.blood) |
| `./pulse --kit` | Click a job, press **s** to sort, then resize below 60×12 to see the compact table. | [Job table](viewer/kit.blood) |
| `./pulse --ops` | At 64×16 or larger, press **t** to switch environments, **j/k** to select a group and **?** for help. | [Service console](viewer/ops.blood) |
| `./pulse --demo` | Type a project name, Tab to Build and press Enter. Esc quits. | [Build queue](viewer/demo.blood) |
| `./pulse --async` | Press **r** to count primes, **x** to interact during work and **c** to cancel. | [Background job](viewer/async.blood) |
| `./pulse --find lib/app.blood` | Type `register`, press Enter to open a match, then Esc to return or quit. | [Line picker](viewer/find.blood) |
| `./pulse --tasks README.md` | Treat each line as a task. **x** toggles it without writing to the file. | [Checklist](viewer/workloads.blood) |

Use **q** to exit the job table, console, background job or checklist. The dashboards use simulated data. For logs, run `./pulse FILE` and use **j/k**, **d/u** and **g/G** to scroll, page and jump. The `--fast` path substitutes `?` for each byte outside printable ASCII. Use `--mmap` only with files that will remain unchanged while open.

## How an update reaches the screen

The [launch example](examples/launch/main.blood) starts the event loop with `pulse.run(mut steps, draw, update, .Some(terminal.caps_from_env()))`. The optional final argument picks up terminal settings such as `NO_COLOR`. Omit it for the original truecolor defaults. For a scrolling editor, call `sync_scroll_with` using the current viewport size and `f.screen.grid.width_method` before drawing.

1. **Draw** takes space from `f.area()` using `rows` and `cols`. Each call consumes up to the available space. Pass the remaining rectangle to the widget.
2. **Route input** with a stable, nonzero ID. The checklist uses ID 1 for both `draw` and `update`. Zero means no focus. Return `false` from the app's update callback to quit.
3. **Redraw** everything on a full pass, including after resize. Incremental passes retain cells but discard hit targets and cursor state. Draw interactive widgets on every pass so they register again. Clear an area before replacing longer text with shorter text. For a simpler full redraw loop, see `pulse.run_full` in [the app runtime](lib/app.blood).
4. **Test** with `pulse.Frame.new(width, height)`. Route events through `f.route`, call `begin_incremental()` before an update draw and compare against a fresh frame with `matches`. It checks styled cells, cursor visibility and visible position, focus and ordered hit targets. [The job table test](viewer/kit.blood) also checks encoded terminal output.

## Verify and measure

```sh
blood test
bench/run.sh --verify
```

The second command uses Blood and `uv` on a Unix-like host. It checks the frozen workspace, runs optimized tests, builds the viewer, checks CLI usage and exercises compact and asynchronous views in a pseudoterminal. Run `blood check` after source changes to sync the workspace first.

To compare two local builds, run `bench/run.sh --perf --save /tmp/pulse-before.json` with a new filename, make the change, then run `bench/run.sh --perf --compare /tmp/pulse-before.json` on the same machine. Saving again to the same path appends another result. The [comparison script](bench/regression.py) expects a single result per file.

See [performance comparisons and reproduction commands](bench/README.md) for CPU time, frame latency and output size across Pulse, Blood TUI, Ratatui and Bubble Tea. Compare the [Pulse filter CLI with bfzf](bench/README.md#pulse-vs-bfzf) using `bench/run.sh --bfzf`.

## License

Pulse is available under the [MIT License](LICENSE). Some library components are adapted from [Blood](lib/LICENSE-Blood), and the finder example ports code from [fzf](examples/fzf/LICENSE-fzf). Both are also MIT licensed.
