"""Reproduce a one-nanosecond timing defect and corrected trace."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wavescope.vcd import read,time_fs
from wavescope.compare import compare
from wavescope.report import write
ROOT=Path(__file__).resolve().parents[1]
mapping={"tb.dut.ready":"run.core.ready_o","tb.dut.irq":"run.core.irq_o","tb.dut.response":"run.core.response_o"}
out=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"output"
for variant in ("fault","fixed"):
    r=compare(read(ROOT/"examples/expected.vcd"), read(ROOT/f"examples/actual-{variant}.vcd"),mapping=mapping,start_fs=time_fs("90ns"))
    assert r["result"]==("fail" if variant=="fault" else "pass")
    if variant=="fault":
        assert r["first_divergence_fs"]==time_fs("100ns")
        assert sum(p["mismatch_fs"] for p in r["signals"])==time_fs("1ns")
    write(r,out/variant)
    print(variant,r["result"],r["first_divergence_fs"])
