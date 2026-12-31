# WaveScope — Digital Verification Debugger

[![Tests](https://github.com/niketansorte2005-sketch/wavescope-verification-debugger/actions/workflows/ci.yml/badge.svg)](https://github.com/niketansorte2005-sketch/wavescope-verification-debugger/actions/workflows/ci.yml)

WaveScope compares expected and observed digital signal waveforms to locate the first divergence, instead of requiring an engineer to scan a long trace by eye. It uses a bounded four-state VCD parser, exact time normalization, hierarchical signal mapping and an offline waveform-difference report.

![Expected and actual synthetic digital traces with a one-nanosecond mismatch highlighted](docs/demo/fault/waveforms.svg)

**Synthetic demo:** expected `ready` changes at 100 ns; actual `ready_o` changes at 101 ns. The traces use different time resolutions (1 ns and 100 ps), so the tool converts both to exact femtoseconds before comparing. The red band marks the single 1 ns disagreement, not a real chip measurement. [Fault JSON](docs/demo/fault/comparison.json) · [Corrected trace](docs/demo/fixed/waveforms.svg) · [Report source](docs/demo/fault/report.html) · [Passed CI run](https://github.com/niketansorte2005-sketch/wavescope-verification-debugger/actions/runs/52974117888)

## What it does

- Parses scalar and binary-vector digital VCD changes, hierarchical scopes, aliases, standard timescales and X/Z states.
- Allows explicit name mappings across different simulation hierarchies and optional signal selection; absent signals or differing widths fail rather than substituting a value.
- Compares piecewise-constant traces in a half-open common window; reports the first mismatch, durations and logic/unknown/high-impedance mismatch classes.
- Generates a self-contained HTML report, machine-readable JSON and real SVG waveform plot. The report makes no network requests.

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

24 unit and integration tests passed locally with Python 3.12.16, including all six timescale units, aliases, X/Z handling, parser errors, exact cross-resolution comparisons, 100 deterministic randomized trace comparisons against a discrete reference, CLI codes, report creation and HTML escaping. The repository test workflow regenerates and byte-compares the example reports.

| Case | Verified |
|---|---|
| Synthetic fault | Three mapped signals; one ready mismatch, exactly 100–101 ns. |
| Corrected | Three signals equal over [90 ns, 120 ns). |
| Parser | Rejects malformed timestamps, vectors, timescales and unsupported declarations. |

## Applications and future work

Useful for learning RTL verification, comparing expected golden traces against simulated outputs, reviewing regressions and explaining timing mismatches without proprietary viewers. Future work: streamed parsing for very large traces, bit-slice selection, configurable X policies, tolerance windows and simulator-generated fixtures. No physical chip, UVM environment or HDL simulator was used in this release.

Original AI-assisted learning portfolio implementation. MIT License.
