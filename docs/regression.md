# Regression workflow

Choose a known-good trace as reference for each scenario (reference generation is outside WaveScope). Record observed traces from the corresponding simulation; a run's clock resolution and hierarchy may differ. Make a manifest in the directory containing the VCDs.

```json
{
  "cases": [
    {
      "id": "reset-sequence",
      "expected": "golden.vcd",
      "actual": "observed.vcd",
      "mapping": {"tb.dut.ready": "run.core.ready_o"},
      "signals": ["tb.dut.ready"],
      "start": "90ns",
      "end": "120ns"
    }
  ]
}
```

All paths must resolve inside the manifest directory. Case identifiers are limited to letters, numbers, hyphens and underscores. A bad trace is recorded as a case processing error; an invalid manifest rejects the entire batch. Run against a new empty output directory to avoid attributing stale evidence to the latest attempt.

**Exit codes:** 0 all cases pass, 1 at least one comparison failed and no processing error, 2 manifest or processing error. Passing and failing cases both receive individual waveform reports where input parsing succeeds.

## How to read the regression report

1. A failing row's earliest timestamp is where the first compared signal differs (not the first internal cause).
2. The first-signal list includes ties. Visit the case report for the full intervals.
3. The triage ranking orders symptoms by earliest-case count, failing-case frequency and cumulative mismatch time, rather than implying causation.
4. A bit-duration entry identifies which rightmost-relative vector positions differ; e.g., b2 indicates position two counting the LSB as zero. If multiple bits differ simultaneously their summed bit durations exceed the signal disagreement duration, which is not a contradiction.
5. X and Z mismatches are explicit. An absent mapped signal or width mismatch appears as a mapping error, with no invented value or duration.

The six-case fixture includes one known-correct baseline, two independent late-ready cases, an early IRQ glitch, and unknown/incorrect bit 2 in the response bus. These intentionally crafted traces are synthetic; they do not represent execution of a hardware design or an HDL verification environment. In actual use engineers should investigate the logic, reset, stimulus, design hierarchy and simulator settings around the first differing transition.
