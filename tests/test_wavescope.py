import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import random
from wavescope.vcd import parse,read,time_fs,VcdError
from wavescope.compare import compare,value_at
from wavescope.report import write,svg

ROOT=Path(__file__).resolve().parents[1]
def fixture(changes,tick="1ns",width=1,name="q",extra=""):
    return parse(f"$timescale {tick} $end $scope module top $end $var wire {width} ! {name} $end {extra} $upscope $end $enddefinitions $end "+changes)

class VCDTests(unittest.TestCase):
    def test_all_units(self):
        for unit,scale in {"s":10**15,"ms":10**12,"us":10**9,"ns":10**6,"ps":10**3,"fs":1}.items():
            self.assertEqual(fixture("0! #5",f"100{unit}").end_fs,500*scale)
    def test_initial_and_same_timestamp(self):
        t=fixture("$dumpvars x! $end #2 0! 1! #4")
        self.assertEqual(t.events("top.q"),[(0,"x"),(2_000_000,"1")])
    def test_alias(self):
        t=fixture("0! #5 1! #10",extra="$var reg 1 ! copy $end")
        self.assertEqual(t.events("top.q"),t.events("top.copy"))
    def test_vectors(self):
        t=fixture("b1 ! #1 bX ! #2 bZ1 ! #3",width=4)
        self.assertEqual([v for _,v in t.events("top.q")],["0001","xxxx","zzz1"])
    def test_reject_bad_timescale(self):
        with self.assertRaises(VcdError):fixture("0! #5","2ns")
    def test_reject_wrong_width(self):
        with self.assertRaises(VcdError):fixture("b111 ! #5",width=2)
    def test_reject_scalars_for_vector(self):
        with self.assertRaises(VcdError):fixture("1! #5",width=2)
    def test_reject_undeclared_id(self):
        with self.assertRaises(VcdError):fixture("1? #5")
    def test_reject_backwards_time(self):
        with self.assertRaises(VcdError):fixture("#5 0! #4")
    def test_reject_unsupported_dump(self):
        with self.assertRaises(VcdError):fixture("$dumpoff x! $end #10")
    def test_reject_real(self):
        with self.assertRaises(VcdError):parse("$timescale 1ns $end $var real 1 ! value $end $enddefinitions $end #1")
    def test_duration_exact(self):
        self.assertEqual(time_fs("101 ns"),101_000_000)
        with self.assertRaises(VcdError):time_fs("1.1ns")
class CompareTests(unittest.TestCase):
    def test_cross_scale(self):
        a=fixture("0! #100 1! #120")
        b=fixture("0! #1000 1! #1200","100ps")
        self.assertEqual(compare(a,b)["result"],"pass")
    def test_one_ns_fault(self):
        a=fixture("0! #100 1! #120")
        b=fixture("0! #1010 1! #1200","100ps")
        p=compare(a,b)["signals"][0]
        self.assertEqual(p["first_divergence_fs"],100_000_000)
        self.assertEqual(p["mismatch_fs"],1_000_000)
    def test_unknown_and_impedance_distinct(self):
        a=fixture("x! #2 z! #4 0! #8")
        b=fixture("z! #2 x! #4 x! #8")
        p=compare(a,b)["signals"][0]
        self.assertEqual([s["reason"] for s in p["segments"]],["high_impedance_mismatch","high_impedance_mismatch","unknown_mismatch"])
    def test_initial_unknown(self):
        a=fixture("#5 1! #10")
        b=fixture("0! #5 1! #10")
        self.assertEqual(compare(a,b)["signals"][0]["mismatch_fs"],5_000_000)
    def test_mapping(self):
        self.assertEqual(compare(fixture("0! #5"),fixture("0! #5",name="other"),mapping={"top.q":"top.other"})["result"],"pass")
    def test_missing_and_width(self):
        r=compare(fixture("0! #5"),fixture("0! #5",name="other"))
        self.assertEqual(r["signals"][0]["status"],"missing_signal")
        self.assertIsNone(r["first_divergence_fs"])
        r=compare(fixture("0! #5"),fixture("b0 ! #5",width=2))
        self.assertEqual(r["signals"][0]["status"],"width_mismatch")
    def test_horizon_and_end_exclusion(self):
        a=fixture("0! #5 1! #10")
        b=fixture("0! #5")
        self.assertEqual(compare(a,b)["result"],"pass")
        with self.assertRaises(VcdError):compare(a,b,end_fs=6_000_000)
    def test_window_start_carries_value(self):
        a=fixture("0! #5 1! #10");b=fixture("0! #6 1! #10")
        self.assertEqual(compare(a,b,start_fs=5_500_000)["signals"][0]["mismatch_fs"],500_000)
    def test_random_discrete_reference(self):
        rng=random.Random(123)
        for _ in range(100):
            vals=[[rng.choice("01xz") for _ in range(12)] for _ in range(2)]
            traces=[fixture(" ".join(f"#{i} {v}!" for i,v in enumerate(vs))+" #12","1fs") for vs in vals]
            p=compare(*traces)["signals"][0]
            self.assertEqual(p["mismatch_fs"],sum(x!=y for x,y in zip(*vals)))
class ReportTests(unittest.TestCase):
    def test_demo_cli_and_report(self):
        with tempfile.TemporaryDirectory() as d:
            result=subprocess.run([sys.executable,"examples/run_demo.py",d],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            r=json.loads((Path(d)/"fault/comparison.json").read_text())
            self.assertEqual(r["first_divergence_fs"],100_000_000)
            self.assertIn("logic_mismatch",(Path(d)/"fault/report.html").read_text())
            self.assertTrue((Path(d)/"fixed/waveforms.svg").exists())
    def test_escape_svg(self):
        a=fixture("0! #5",name="<script>")
        self.assertIn("&lt;script&gt;",svg(compare(a,a)))
    def test_cli_codes(self):
        with tempfile.TemporaryDirectory() as d:
            args=[sys.executable,"-m","wavescope","examples/expected.vcd","examples/actual-fault.vcd","--output",d]
            self.assertEqual(subprocess.run(args,cwd=ROOT,capture_output=True).returncode,1)
            self.assertEqual(subprocess.run(args+["--end","900ns"],cwd=ROOT,capture_output=True).returncode,2)
if __name__=="__main__":
    unittest.main()
