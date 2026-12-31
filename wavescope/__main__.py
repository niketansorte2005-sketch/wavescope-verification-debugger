import argparse
import sys
from .vcd import read, time_fs, VcdError
from .compare import compare
from .report import write, duration

def main(argv=None):
    p = argparse.ArgumentParser(description="Compare four-state digital VCD waveforms.")
    p.add_argument("expected")
    p.add_argument("actual")
    p.add_argument("--signal", action="append", help="Expected hierarchical signal (repeatable; default all)")
    p.add_argument("--map", action="append", default=[], metavar="EXPECTED=ACTUAL")
    p.add_argument("--start", default="0fs", help="Inclusive start, e.g. 90ns")
    p.add_argument("--end", help="Exclusive end, e.g. 120ns; default common horizon")
    p.add_argument("--output", default="output")
    args=p.parse_args(argv)
    try:
        mapping={}
        for item in args.map:
            if item.count("=")!=1:
                raise VcdError("mapping must be EXPECTED=ACTUAL")
            a,b=item.split("=")
            if not a or not b or a in mapping:
                raise VcdError("empty or duplicate mapping")
            mapping[a]=b
        r=compare(read(args.expected),read(args.actual),args.signal,mapping,time_fs(args.start),time_fs(args.end) if args.end else None)
        write(r,args.output)
        print(f'{r["result"].upper()}: {len(r["signals"])} signal(s); first divergence {duration(r["first_divergence_fs"])}; mapping errors {r["mapping_errors"]}; report {args.output}/report.html')
        return 0 if r["result"]=="pass" else 1
    except (VcdError,OSError,UnicodeError) as e:
        print(f"WaveScope: {e}",file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
