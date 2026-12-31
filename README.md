# WaveScope — Digital Verification Debugger

[![Tests](https://github.com/niketansorte2005-sketch/wavescope-verification-debugger/actions/workflows/ci.yml/badge.svg)](https://github.com/niketansorte2005-sketch/wavescope-verification-debugger/actions/workflows/ci.yml)

WaveScope is a regression triage workbench for digital verification engineers. Compare batches of expected and observed VCD traces, pinpoint the first divergent signal and bit, rank recurring symptoms across cases, and navigate directly to individual waveform evidence instead of manually scanning every run.

![Generated regression overview from six synthetic cases, with five intentional failures and one passing baseline](docs/demo/regression/overview.svg)

**Regression demo:** one corrected baseline passes; five deliberately faulted cases fail (two delayed ready signals, an early IRQ glitch, an unknown response bit and a logic bit error). The workbench ranks recurring divergent signals, records bit-level mismatch durations and links each case to its waveform. [Regression JSON](docs/demo/regression/regression.json) · [Dashboard source](docs/demo/regression/index.html) · [Verified 31-test regression CI](https://github.com/niketansorte2005-sketch/wavescope-verification-debugger/actions/runs/52975415056)

![Expected and actual synthetic digital traces with a one-nanosecond mismatch highlighted](docs/demo/fault/waveforms.svg)

**Synthetic demo:** expected `ready` changes at 100 ns; actual `ready_o` changes at 101 ns. The traces use different time resolutions (1 ns and 100 ps), so the tool converts both to exact femtoseconds before comparing. The red band marks the single 1 ns disagreement, not a real chip measurement. [Fault JSON](docs/demo/fault/comparison.json) · [Corrected trace](docs/demo/fixed/waveforms.svg) · [Report source](docs/demo/fault/report.html) · [Initial comparison CI run](https://github.com/niketansorte2005-sketch/wavescope-verification-debugger/actions/runs/52974117888)

## Batch regression and bit-level triage

Run the manifest of six synthetic cases from the root (choose a new empty output directory):

```sh
python -m wavescope.regression examples/regression.json --output regression-output
```

An exit status of 1 is expected for these intentional faults. Open `regression-output/index.html`. The workbench records case outcomes, separates parsing/IO errors from mismatches, and ranks signals by how often they are earliest to diverge, then failing-case frequency, then total disagreement duration. The ranking localizes symptoms but cannot infer circuit causes. Relative bit indices count from the right-hand (LSB) position, independent of the VCD declaration's range labels. For a production regression, use a JSON case manifest with unique IDs, relative paths confined to its directory, optional signal selection and mappings and a time window. See the included manifest and [workflow details](docs/regression.md).

## What it does

- Parses scalar and binary-vector digital VCD changes, hierarchical scopes, aliases, standard timescales and X/Z states.
- Allows explicit name mappings across different simulation hierarchies and optional signal selection; absent signals or differing widths fail rather than substituting a value.
- Compares piecewise-constant traces in a half-open common window; reports the first mismatch, durations and logic/unknown/high-impedance mismatch classes.
- Generates a self-contained HTML report, machine-readable JSON and real SVG waveform plot. The report makes no network requests.
- Runs batch regressions, produces a case dashboard and links waveforms, separates input errors, and ranks recurring divergent signals with per-bit and per-class disagreement durations.

## Quick start

Requires Python 3.10+ (standard library only). From the repository root:

```sh
python -m unittest discover -s tests -v
python examples/run_demo.py output
```

Open `output/fault/report.html` and `output/fixed/report.html` in a browser. The deliberately bad trace fails, the corrected trace passes. The demo verifies that the first divergence is exactly 100 ns and the mismatch is 1 ns.

Compare your own expected and observed VCDs:

```sh
python -m wavescope examples/expected.vcd examples/actual-fault.vcd \
  --signal tb.dut.ready --map tb.dut.ready=run.core.ready_o \
  --start 90ns --end 120ns --output output/single
```

Exit codes: **0** pass, **1** difference or mapping error, **2** invalid input/window/file. A failing comparison still writes the report. The parser does not execute VCD contents.

## Architecture

```text
Expected VCD      Actual VCD
     |                |
     +--> digital parser + time normalization
                     |
             hierarchical signal mapping
                     |
        merge timestamp boundaries (exact fs)
                     |
        duration + first-divergence classification
                     |
        offline JSON / HTML / SVG verification report
```

The parser retains event histories by identifier, so aliases share values. The comparison sweeps the **union** of change boundaries, not every femtosecond, making it practical for long intervals with few transitions. Equal timestamps collapse to their final value. This is an interval/state comparison, not a delta-cycle or event-region simulator.

## Supported semantics and limitations

| Case | Policy |
|---|---|
| Time | Standard 1/10/100 s, ms, us, ns, ps or fs timescales; exact integer femtoseconds. |
| Vector | Binary changes, up to 4096 bits; short values extended with leading 0, X or Z according to the first symbol. |
| Hierarchy | Unique dot-separated scope/reference names; equal-width identifier aliases. Ranges parsed syntactically, not used to reverse bit ordering or compare bit-select slices. |
| Initial data | A signal before its first value change is X (unknown). |
| Four-state values | Exact match, including X=X and Z=Z; X and Z differ. Z mismatch takes classification precedence over X. |
| Missing / width mismatch | Explicit mapping error; no fabricated duration. |
| Horizon | Compare [start,end), default end is the smaller final VCD timestamp. Final timestamp itself is not compared. Actual-only signals are listed, not treated as failures unless selected through a mapping. |
| Limits | Digital subset only. Rejects real/string values, dump on/off and unsupported control commands; no delta-cycle, analog, setup/hold, metastability, bit slicing, or UVM functionality. Large traces are loaded into memory. |

If the expected trace has a different terminal horizon, the remainder is intentionally not compared. Choose an explicit window within both traces, and include a terminal timestamp beyond the last transition.

## Validation

31 unit and integration tests passed locally with Python 3.12.16, including all six timescale units, aliases, X/Z handling, parser errors, exact cross-resolution comparisons, 100 deterministic randomized trace comparisons against a discrete reference, CLI codes, report creation HTML escaping, batch manifest validation, path confinement, earliest signal ties, bit localization, and stale-output rejection. The repository test workflow regenerates and byte-compares the example reports.

| Case | Verified |
|---|---|
| Synthetic fault | Three mapped signals; one ready mismatch, exactly 100–101 ns. |
| Corrected | Three signals equal over [90 ns, 120 ns). |
| Parser | Rejects malformed timestamps, vectors, timescales and unsupported declarations. |
| Regression | Six cases: one pass, five intentional failures, zero processing errors. Response bit 2 disagrees for 5 ns across two separate case windows; ready also recurs in two cases. |

## Applications and future work

Useful for learning RTL verification, comparing expected golden traces against simulated outputs, reviewing regressions and explaining timing mismatches without proprietary viewers. Future work: streamed parsing for very large traces, bit-slice selection, configurable X policies, tolerance windows and simulator-generated fixtures. No physical chip, UVM environment or HDL simulator was used in this release.

Original AI-assisted learning portfolio implementation. MIT License.
