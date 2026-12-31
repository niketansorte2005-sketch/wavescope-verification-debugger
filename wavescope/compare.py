"""Compare piecewise-constant VCD signals over a common half-open time window."""
from bisect import bisect_right
from dataclasses import dataclass, asdict
from .vcd import Trace, VcdError

@dataclass(frozen=True)
class Segment:
    start_fs: int
    end_fs: int
    expected: str
    actual: str
    reason: str

def value_at(events, width, time):
    positions = [t for t, _ in events]
    i = bisect_right(positions, time) - 1
    return events[i][1] if i >= 0 else "x" * width

def classify(a, b):
    if a == b:
        return "match"
    if "z" in a or "z" in b:
        return "high_impedance_mismatch"
    if "x" in a or "x" in b:
        return "unknown_mismatch"
    return "logic_mismatch"

def pair_segments(a, b, width, start, end):
    points = sorted({start, end} | {t for t, _ in a+b if start < t < end})
    ia = ib = 0
    va = vb = "x" * width
    segments = []
    for left, right in zip(points, points[1:]):
        while ia < len(a) and a[ia][0] <= left:
            va = a[ia][1]; ia += 1
        while ib < len(b) and b[ib][0] <= left:
            vb = b[ib][1]; ib += 1
        reason = classify(va, vb)
        if segments and (segments[-1].expected, segments[-1].actual, segments[-1].reason) == (va, vb, reason):
            previous = segments.pop()
            segments.append(Segment(previous.start_fs, right, va, vb, reason))
        else:
            segments.append(Segment(left, right, va, vb, reason))
    return segments

def compare(expected: Trace, actual: Trace, selected=None, mapping=None, start_fs=0, end_fs=None):
    mapping = mapping or {}
    names = list(selected) if selected else sorted(expected.signals)
    if len(names) != len(set(names)):
        raise VcdError("duplicate selected signal")
    if set(mapping) - set(names):
        raise VcdError("mapped signal must be among selected expected signals")
    common = min(expected.end_fs, actual.end_fs)
    end = common if end_fs is None else end_fs
    if not 0 <= start_fs < end <= common:
        raise VcdError("comparison window must be nonempty and within both trace horizons")
    pairs = []
    first = None
    skipped = 0
    for name in names:
        actual_name = mapping.get(name, name)
        item = {"expected": name, "actual": actual_name}
        if name not in expected.signals or actual_name not in actual.signals:
            item.update(status="missing_signal", width=None, segments=[], mismatch_fs=None, first_divergence_fs=None)
            skipped += 1
        elif expected.signals[name].width != actual.signals[actual_name].width:
            item.update(status="width_mismatch", width=None, segments=[], mismatch_fs=None, first_divergence_fs=None)
            skipped += 1
        else:
            width = expected.signals[name].width
            segs = pair_segments(expected.events(name), actual.events(actual_name), width, start_fs, end)
            mismatches = [s for s in segs if s.reason != "match"]
            divergence = mismatches[0].start_fs if mismatches else None
            if divergence is not None:
                first = divergence if first is None else min(first, divergence)
            item.update(status="mismatch" if mismatches else "match", width=width,
                        segments=[asdict(s) for s in segs],
                        mismatch_fs=sum(s.end_fs-s.start_fs for s in mismatches),
                        first_divergence_fs=divergence)
        pairs.append(item)
    return {"window": {"start_fs": start_fs, "end_fs": end}, "expected_end_fs": expected.end_fs,
            "actual_end_fs": actual.end_fs, "expected_tick_fs": expected.tick_fs, "actual_tick_fs": actual.tick_fs,
            "result": "pass" if all(p["status"] == "match" for p in pairs) else "fail",
            "first_divergence_fs": first, "mapping_errors": skipped,
            "signals": pairs, "uncompared_actual": sorted(set(actual.signals)-{p["actual"] for p in pairs})}
