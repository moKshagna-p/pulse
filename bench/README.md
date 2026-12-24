# Pulse performance comparisons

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

Measured on 2026-12-24 on an Apple M3 running macOS 27.2.1, arm64, on battery power. Both invocations used [5aba2f9](https://github.com/moKshagna-p/pulse/commit/5aba2f9) plus then-uncommitted work: the library files regrouped into folders, and the gallery, slider and layout changes.

Each pair shows **first run / second run**. Each value is the median of four rounds. CPU is child process user plus system time per action. Frame p95 is the 95th percentile within each round. Bytes are the mean PTY output per action and were identical across the two runs. Memory is resident size after the last key. First frame runs from process fork to the first complete screen. Lower is better in every column. The cards in the [main README](../README.md) average the two runs for the 200×50 dashboard.

| Workload | Implementation | CPU µs/action | Frame p95 µs | Bytes/action | Memory MiB | First frame ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Dashboard 80×24 | Pulse | 39.31 / 38.63 | 71.56 / 64.90 | 362.82 | 2.80 / 2.80 | 9.34 / 10.15 |
| | Blood TUI | 64.76 / 61.52 | 100.04 / 90.85 | 397.15 | 2.70 / 2.70 | 10.55 / 6.46 |
| | Ratatui | 138.93 / 158.81 | 186.60 / 198.23 | 566.77 | 2.94 / 2.92 | 6.99 / 8.03 |
| | Bubble Tea | 635.37 / 684.64 | 7732.81 / 7862.21 | 400.07 | 13.79 / 13.91 | 18.03 / 18.42 |
| Dashboard 200×50 | Pulse | 47.90 / 47.90 | 93.98 / 92.17 | 759.96 | 3.05 / 3.05 | 5.44 / 5.80 |
| | Blood TUI | 80.75 / 80.77 | 117.15 / 117.98 | 803.33 | 3.01 / 3.01 | 4.11 / 4.21 |
| | Ratatui | 250.82 / 252.96 | 284.31 / 281.48 | 1250.88 | 3.70 / 3.70 | 4.56 / 4.64 |
| | Bubble Tea | 800.65 / 800.74 | 6334.94 / 6352.79 | 899.07 | 16.59 / 16.71 | 15.75 / 15.85 |
| Help 80×24 | Pulse | 26.07 / 23.76 | 49.62 / 40.96 | 341.00 | 2.80 / 2.80 | 8.41 / 7.67 |
| | Blood TUI | 51.04 / 50.48 | 70.96 / 92.25 | 403.00 | 2.70 / 2.69 | 6.53 / 6.52 |
| | Ratatui | 125.09 / 121.03 | 157.50 / 181.31 | 544.00 | 2.89 / 2.95 | 6.35 / 5.16 |
| | Bubble Tea | 585.15 / 541.21 | 7639.31 / 7798.56 | 393.50 | 13.33 / 13.09 | 17.05 / 16.59 |

Pulse used the least CPU, had the lowest p95 latency and wrote the fewest bytes in all three workloads, in both runs. Blood TUI used 1–4% less memory. Pulse was slower than Ratatui to its first frame in every workload, and slower than Blood TUI in all but one of the six comparisons. First-frame times vary widely between runs, so repeat them on your own hardware before drawing conclusions.

These results cover the implementations below. Scheduling, terminal size, renderer strategy and frame pacing affect the measurements. In particular, Bubble Tea's 120 FPS setting can defer output until the next frame even when CPU use is low.

| Implementation | Build used |
| --- | --- |
| [Pulse](../viewer/ops.blood) and [Blood TUI](official/ops.blood) | Blood 0.0.19, [locked dependencies](../package.lock), [shared model](../examples/ops/model.blood) |
| [Ratatui](rat/src/ops.rs) | Ratatui 0.30.2, rustc 1.94.1, [Cargo.lock](rat/Cargo.lock) |
| [Bubble Tea](tea/ops.go) | Bubble Tea v2.4.1, Go 1.27.1, [120 FPS](tea/main.go) |

## Pulse finder vs fzf

With fzf 0.71.0 on your PATH, run the [interactive comparison](finder.py) from the repository root.

```sh
bench/run.sh --fzf-native
```

The [finder example](../examples/finder/main.blood) is a port of fzf to Blood and Pulse. Both programs load 50,000 paths and replay the same keys. The harness takes the expected ranking from `fzf --filter`, then checks the text of every screen and the final selection.

Measured on 2026-12-24 with Pulse [7468c12](https://github.com/moKshagna-p/pulse/commit/7468c12) on an Apple M3 running macOS 27.2.1, arm64, on battery power. Each pair shows **first run / second run**. Each value is the median of six launches. Frame times run from the keypress to the PTY read that completes the expected screen. Startup includes loading the paths. The cards in the [main README](../README.md) average the two runs. Lower is better in every column.

| Workload | Program | CPU µs/action | Frame p50 µs | Frame p95 µs | Bytes/action | Memory MiB | Startup ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fuzzy search | Pulse | 1783.38 / 1770.01 | 121.32 / 129.39 | 1109.21 / 1210.33 | 427.10 / 427.10 | 18.16 / 18.29 | 5.59 / 5.68 |
| | fzf | 4368.28 / 4342.68 | 681.66 / 695.11 | 2765.65 / 2914.94 | 3252.88 / 3275.07 | 44.20 / 44.55 | 21.09 / 21.20 |
| Scroll and select | Pulse | 663.64 / 661.36 | 20.77 / 20.65 | 29.79 / 31.71 | 144.53 / 144.53 | 12.25 / 12.05 | 6.10 / 5.91 |
| | fzf | 262.10 / 255.34 | 95.06 / 107.79 | 298.12 / 297.48 | 1156.46 / 1156.46 | 19.68 / 19.77 | 21.23 / 21.18 |
| Live preview | Pulse | 1927.36 / 1965.76 | 2340.49 / 2392.91 | 2631.90 / 2663.29 | 180.29 / 180.29 | 9.47 / 9.47 | 7.83 / 7.68 |
| | fzf | 600.83 / 591.46 | 2916.94 / 2960.85 | 3395.02 / 3497.10 | 2412.79 / 2412.79 | 17.09 / 17.16 | 24.33 / 24.33 |

The Pulse finder finished frames sooner, started faster, used less memory and wrote fewer bytes in every workload. It also used less CPU while searching. fzf used less CPU when scrolling and previewing. Live preview p95 varies between runs, and an earlier pair had the two programs level.

Both programs get the same options, input file, terminal size and keys, and either may use every core. The order alternates between launches. Half of the search keys are backspaces, which Pulse answers from saved results. A separate check over five launches counted only the typed letters. Its p95 was 1.4 ms for Pulse and 3.8 ms for fzf on these paths, and 1.2 ms against 2.4 ms on 38,226 real file paths. fzf is still quicker on some single keys, such as a second letter that leaves the visible rows unchanged.

With default options, the rankings also matched on 300 queries over 40,000 real paths. They can still differ from fzf with options such as `--tiebreak`, `--scheme=path` and `--exact`, with search operators such as `^` and `|`, and on non-ASCII text.

### Scan speed with `--bench`

fzf's `--bench` option repeats a `--filter` search without drawing anything and reports the average time. The Pulse finder accepts the same option with whole durations such as `500ms`, `3s` or `1m`.

```sh
examples/fzf/bin/native --filter abc --bench 3s < /usr/share/dict/words
bench/run.sh --fzf-scan
```

The second command builds the finder and compares both programs on the 235,976 words in macOS's `/usr/share/dict/words` and on the 50,000 paths used above. It first checks that both print the same results in the same order. Measured on 2026-12-24 with Pulse [7468c12](https://github.com/moKshagna-p/pulse/commit/7468c12) on the same machine. Each cell shows the average milliseconds per scan as **first run / second run**. Lower is better.

| List | Query | Matches | Pulse | fzf | Pulse, 1 thread | fzf, 1 thread |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Words | `abc` | 1,155 | 0.67 / 0.69 | 0.86 / 0.90 | 3.57 / 3.57 | 5.11 / 5.11 |
| Words | `a` | 145,445 | 2.04 / 2.02 | 3.44 / 3.52 | 7.22 / 7.25 | 12.30 / 12.33 |
| Words | `ing` | 10,301 | 0.89 / 0.93 | 1.23 / 1.25 | 4.53 / 4.53 | 7.20 / 7.20 |
| Words | `zebra` | 9 | 0.52 / 0.55 | 0.56 / 0.58 | 2.79 / 2.79 | 3.21 / 3.22 |
| Paths | `s` | 50,000 | 0.49 / 0.49 | 1.28 / 1.29 | 1.24 / 1.25 | 4.58 / 4.50 |
| Paths | `srh` | 50,000 | 1.52 / 1.52 | 3.06 / 3.04 | 6.57 / 6.66 | 13.82 / 13.79 |
| Paths | `pym49` | 1,623 | 0.23 / 0.23 | 0.34 / 0.34 | 0.75 / 0.75 | 1.52 / 1.53 |

Pulse was faster on every query here. The gap is smallest for `zebra`, where almost every word is rejected and scoring hardly matters.

#### The command from fzf's manual

fzf's manual gives this example, which the Search speed card uses:

```sh
cat /usr/share/dict/words | fzf --filter abc --bench 10s
```

Each program ran it three times on the same machine and commit, in alternating order. Memory is the peak resident size from `/usr/bin/time -l`. fzf has no benchmark for whole-program memory, so the table also shows the same search run once without `--bench`. Repeating the search raises fzf's peak.

| | Pulse | fzf |
| --- | ---: | ---: |
| Average scan ms, three runs | 0.66 / 0.67 / 0.67 | 0.84 / 0.86 / 0.90 |
| Peak MiB, one search | 12.6 | 25.3 |
| Peak MiB, 10 s of `--bench` | 12.8 | 47.8 |
| Reading the list through the pipe, ms | 115 / 102 / 104 | 91 / 93 / 92 |

Both print the same 1,155 words in the same order. fzf read the list slightly faster.

## Pulse vs bfzf

Run the [filter comparison](bfzf.py) from the repo root with Git, Blood 0.0.19 and uv.

```sh
blood pkg fetch
blood check
bench/run.sh --bfzf
```

The runner uses Blood's Git cache. Set `BLOOD_REPO` to a local Blood repository containing [2d107f13](https://github.com/anomalyco/blood/tree/2d107f137191b2c89b36998034017627a48fbf34) to override it. A partial clone may fetch missing files on the first run.

The [Pulse filter CLI](../examples/filter/main.blood) and [bfzf](https://github.com/anomalyco/blood/tree/2d107f137191b2c89b36998034017627a48fbf34/apps/bfzf) both use Blood's fuzzy matcher. This measures single-worker command-line filtering, including process startup, input, ranking and output to a file. It excludes terminal rendering.

The first four queries follow [Blood's tui-stack benchmark](https://github.com/anomalyco/blood/blob/2d107f137191b2c89b36998034017627a48fbf34/bench/tui-stack/run.sh). We use the release revision above for the corpus, repeating 6,888 Git paths in tree order to reach 100,000 lines (3,238,880 bytes). The runner checks the corpus hash, builds both programs with `--release --opt 2 --lto thin`, and runs each with `-j 1`. Every invocation must agree on exit status and byte-for-byte ranked output.

Measured on 2026-12-23 with Pulse `06a15aa` on Apple M3, macOS 27.2.1 arm64. Each cell shows the first and second run. Each run reports median milliseconds over 24 timed pairs after two warmup pairs, alternating which program runs first. Lower is better.

| Query | Matches | bfzf ms | Pulse ms |
| --- | ---: | ---: | ---: |
| `instclose` | 0 | 3.895 / 3.659 | 3.769 / 3.558 |
| `cli_verdict` | 45 | 3.667 / 3.180 | 3.541 / 3.134 |
| `test` | 46,090 | 6.256 / 5.886 | 6.029 / 5.656 |
| `compiler blood !test` | 15,719 | 7.951 / 7.482 | 5.941 / 5.613 |
| Extra prefix query `^apps/` | 8,670 | 3.161 / 2.992 | 3.918 / 3.682 |
| Extra exclusion query `!test` | 66,351 | 6.589 / 6.547 | 5.254 / 5.019 |

Pulse used about 25% less time on the upstream multi-term query. The other three upstream differences were under 4%. On the extra queries, Pulse took 23–24% longer for the prefix and 20–23% less time for the exclusion.

## Focused checks

| Command | What it exercises |
| --- | --- |
| `bench/run.sh --verify` | Frozen release checks, CLI usage, compact jobs and asynchronous work |
| `bench/run.sh --compact` | Pulse at 26×8, including jumps and scrollbar placement |
| `bench/run.sh --kit` | Pulse and Blood TUI job navigation, refreshes, sorting and dialogs |
| `bench/run.sh --async` | Input while idle and busy, cancellation, completion and exit |
| `blood bench -k kit_selection` | In-page selection and incremental drawing without PTY or presentation overhead |
