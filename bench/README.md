# Terminal performance comparisons

[Back to Pulse](../README.md)

## Reproduce the dashboard comparison

From the repository root, run the following on a Unix-like host with Blood, uv, Cargo and Go on your PATH.

```sh
blood check
bench/run.sh --ops
```

The [build script](run.sh) compiles release binaries for Blood and Rust and uses Go's normal build. The [PTY harness](run.py) runs all four programs locally. Each program starts in every position once across four rounds. Each round sends 120 keys, waiting for the expected screen after each key.

- **Dashboard** repeats `njtnk??n` fifteen times to refresh simulated data, change service groups and environments, and open and close help.
- **Help** sends `?` 120 times to alternate between the dashboard and the overlay.

The [expected screens](ops.py) are generated independently of the renderers. The harness checks every row of terminal text after trimming trailing spaces. It does not check color or attributes. The timer stops at the PTY read that completes the expected screen, before emulator replay. This excludes the time a physical display takes to show the frame.

## Results

Measured on 2026-12-23 on an Apple M3 running macOS 27.2.1, arm64. The two invocations used [9813221](https://github.com/moKshagna-p/pulse/commit/9813221) and [d8e80a1](https://github.com/moKshagna-p/pulse/commit/d8e80a1). The changes between them added an example and expanded CLI help. The dashboard renderers and harness were unchanged.

Each pair shows **first run / second run**. Each value is the median of four rounds. CPU is child process user plus system time per action. Frame p95 is the 95th percentile within each round. Bytes are the mean PTY output per action and were identical across the two runs for each configuration. Lower values indicate less work, delay or output.

| Workload | Implementation | CPU µs/action | Frame p95 µs | Bytes/action |
| --- | --- | ---: | ---: | ---: |
| Dashboard 80×24 | Pulse | 38.64 / 56.42 | 99.21 / 142.21 | 362.82 |
| | Blood TUI | 47.93 / 77.83 | 80.08 / 115.88 | 397.15 |
| | Ratatui | 132.89 / 148.16 | 211.15 / 201.54 | 534.40 |
| | Bubble Tea | 668.14 / 931.45 | 7898.08 / 7488.25 | 374.48 |
| Dashboard 200×50 | Pulse | 53.73 / 57.61 | 97.46 / 108.88 | 759.96 |
| | Blood TUI | 82.70 / 86.92 | 119.56 / 131.92 | 803.33 |
| | Ratatui | 255.91 / 259.09 | 288.69 / 290.73 | 1218.52 |
| | Bubble Tea | 821.11 / 811.17 | 6433.90 / 6359.88 | 873.48 |
| Help 80×24 | Pulse | 43.44 / 31.24 | 94.88 / 58.31 | 341.00 |
| | Blood TUI | 36.80 / 57.66 | 49.77 / 74.33 | 403.00 |
| | Ratatui | 117.01 / 143.11 | 170.44 / 193.71 | 504.00 |
| | Bubble Tea | 523.61 / 828.36 | 7948.52 / 7519.02 | 345.50 |

Pulse used the least CPU for both dashboard sizes in both runs. Blood TUI had lower p95 latency at 80×24. The help overlay changed winners between runs, so use repeated measurements on your own hardware before drawing conclusions.

These results cover the implementations below. Scheduling, terminal size, renderer strategy and frame pacing affect the measurements. In particular, Bubble Tea's 120 FPS setting can defer output until the next frame even when CPU use is low.

| Implementation | Build used |
| --- | --- |
| [Pulse](../viewer/ops.blood) and [Blood TUI](official/ops.blood) | Blood 0.0.19, [locked dependencies](../package.lock), [shared model](../examples/ops/model.blood) |
| [Ratatui](rat/src/ops.rs) | Ratatui 0.30.2, rustc 1.94.1, [Cargo.lock](rat/Cargo.lock) |
| [Bubble Tea](tea/ops.go) | Bubble Tea v2.4.1, Go 1.27.1, [120 FPS](tea/main.go) |

## Focused checks

| Command | What it exercises |
| --- | --- |
| `bench/run.sh --verify` | Frozen release checks, CLI usage, compact jobs and asynchronous work |
| `bench/run.sh --compact` | Pulse at 26×8, including jumps and scrollbar placement |
| `bench/run.sh --kit` | Pulse and Blood TUI job navigation, refreshes, sorting and dialogs |
| `bench/run.sh --async` | Input while idle and busy, cancellation, completion and exit |
| `blood bench -k kit_selection` | In-page selection and incremental drawing without PTY or presentation overhead |
