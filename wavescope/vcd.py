"""A deliberately bounded parser for four-state digital VCD traces."""
from dataclasses import dataclass
import re
from pathlib import Path

FS = {"s": 10**15, "ms": 10**12, "us": 10**9, "ns": 10**6, "ps": 10**3, "fs": 1}
DIGITAL = {"wire", "reg", "logic", "bit", "integer", "parameter", "time", "tri", "wand", "wor", "supply0", "supply1", "tri0", "tri1", "triand", "trior", "trireg"}
class VcdError(ValueError):
    pass

@dataclass(frozen=True)
class Signal:
    name: str
    width: int
    code: str

@dataclass
class Trace:
    tick_fs: int
    end_fs: int
    signals: dict[str, Signal]
    changes: dict[str, list[tuple[int, str]]]

    def events(self, name: str):
        return self.changes[self.signals[name].code]

def time_fs(value: str) -> int:
    """Parse an exact non-negative integer duration such as 120ns."""
    m = re.fullmatch(r"(\d+)\s*(fs|ps|ns|us|ms|s)", value.strip())
    if not m:
        raise VcdError(f"invalid duration {value!r}; use integer fs, ps, ns, us, ms or s")
    return int(m[1]) * FS[m[2]]

def _value(raw: str, width: int) -> str:
    raw = raw.lower()
    if not re.fullmatch(r"[01xz]+", raw) or len(raw) > width:
        raise VcdError(f"invalid value {raw!r} for width {width}")
    pad = raw[0] if raw[0] in "xz" else "0"
    return raw.rjust(width, pad)

def parse(text: str) -> Trace:
    tokens = text.split()
    i = 0
    scopes = []
    signals = {}
    widths = {}
    changes = {}
    tick = None
    declared = False
    current = 0
    dump = False

    def take_block(start):
        nonlocal i
        args = []
        while i < len(tokens) and tokens[i] != "$end":
            args.append(tokens[i])
            i += 1
        if i == len(tokens):
            raise VcdError(f"unterminated {start}")
        i += 1
        return args

    def update(code, bits, scalar=False):
        if code not in widths:
            raise VcdError(f"value for undeclared identifier {code!r}")
        if scalar and widths[code] != 1:
            raise VcdError(f"scalar change for vector {code!r}")
        value = _value(bits, widths[code])
        history = changes[code]
        if history and history[-1][0] == current:
            history[-1] = (current, value)  # final value at a timestamp
        elif not history or history[-1][1] != value:
            history.append((current, value))

    while i < len(tokens):
        t = tokens[i]
        i += 1
        if not declared:
            if not t.startswith("$"):
                raise VcdError(f"unexpected header token {t!r}")
            args = take_block(t)
            if t in ("$date", "$version", "$comment"):
                continue
            if t == "$timescale":
                if tick is not None:
                    raise VcdError("multiple timescale declarations")
                m = re.fullmatch(r"(1|10|100)(fs|ps|ns|us|ms|s)", "".join(args))
                if not m:
                    raise VcdError("timescale must use 1, 10 or 100 and a standard unit")
                tick = int(m[1]) * FS[m[2]]
            elif t == "$scope":
                if len(args) != 2 or "." in args[1] or not args[1]:
                    raise VcdError("unsupported scope name")
                scopes.append(args[1])
            elif t == "$upscope":
                if args or not scopes:
                    raise VcdError("unbalanced scope")
                scopes.pop()
            elif t == "$var":
                if len(args) not in (4, 5) or args[0] not in DIGITAL:
                    raise VcdError(f"unsupported variable declaration: {args}")
                _, w, code, ref = args[:4]
                if not w.isdigit() or not 1 <= int(w) <= 4096 or "." in ref:
                    raise VcdError(f"unsupported width/name: {args}")
                width = int(w)
                if len(args) == 5 and not re.fullmatch(r"\[-?\d+(?::-?\d+)?\]", args[4]):
                    raise VcdError("unsupported vector range")
                name = ".".join(scopes + [ref])
                if name in signals or (code in widths and widths[code] != width):
                    raise VcdError(f"duplicate name or conflicting alias width: {name}")
                signals[name] = Signal(name, width, code)
                widths[code] = width
                changes.setdefault(code, [])
            elif t == "$enddefinitions":
                if args or scopes or tick is None or not signals:
                    raise VcdError("incomplete definitions (timescale, variables, balanced scopes required)")
                declared = True
            else:
                raise VcdError(f"unsupported header command {t}")
            continue
        if t == "$comment":
            take_block(t)
        elif t == "$dumpvars":
            if dump:
                raise VcdError("nested dumpvars")
            dump = True
        elif t == "$end" and dump:
            dump = False
        elif t.startswith("#"):
            if dump or not t[1:].isdigit():
                raise VcdError(f"invalid timestamp {t!r}")
            ts = int(t[1:]) * tick
            if ts < current:
                raise VcdError("timestamps must be nondecreasing")
            current = ts
        elif t.startswith("$"):
            raise VcdError(f"unsupported simulation command {t}")
        elif t[0] in "01xXzZ" and len(t) > 1:
            update(t[1:], t[0], scalar=True)
        elif t[0] in "bB":
            if i >= len(tokens):
                raise VcdError("missing vector identifier")
            update(tokens[i], t[1:])
            i += 1
        else:
            raise VcdError(f"unsupported value change {t!r}")
    if not declared or dump:
        raise VcdError("incomplete VCD file")
    return Trace(tick, current, signals, changes)

def read(path: str) -> Trace:
    return parse(Path(path).read_text(encoding="utf-8"))
