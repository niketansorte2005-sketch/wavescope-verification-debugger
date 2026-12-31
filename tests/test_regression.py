import json
import tempfile
import unittest
from pathlib import Path
from wavescope.regression import run, localize
from wavescope.vcd import VcdError, time_fs
from wavescope.compare import compare
from test_wavescope import fixture
ROOT=Path(__file__).resolve().parents[1]
class RegressionTests(unittest.TestCase):
    def test_full_workbench(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=run(ROOT/"examples/regression.json",tmp)
            self.assertEqual(r["counts"],{"pass":1,"fail":5,"error":0})
            self.assertEqual(len(r["triage"]),3)
            self.assertEqual(r["triage"][0]["signal"],"tb.dut.response")
            self.assertEqual(r["triage"][0]["failing_cases"],2)
            self.assertEqual(r["triage"][0]["bits"],{"2":time_fs("5ns")})
            cases={c["id"]:c for c in r["cases"]}
            self.assertEqual(cases["ready-late"]["triage"]["first_divergence_fs"],time_fs("100ns"))
            self.assertEqual(cases["irq-glitch"]["triage"]["first_divergence_fs"],time_fs("104ns"))
            bus=cases["bus-unknown"]["triage"]["signal_details"][0]
            self.assertEqual(bus["bit_mismatch_fs"],{"2":time_fs("2ns")})
            self.assertEqual(bus["reason_fs"],{"unknown_mismatch":time_fs("2ns")})
            self.assertIn("Recurring signal-level symptoms",(Path(tmp)/"index.html").read_text())
    def test_bit_duration_not_signal_duration(self):
        a=fixture("b1111 ! #5",width=4,tick="1fs")
        b=fixture("b1000 ! #2 b1100 ! #5",width=4,tick="1fs")
        item=localize(compare(a,b))["signal_details"][0]
        self.assertEqual(item["mismatch_fs"],5)
        self.assertEqual(item["bit_mismatch_fs"],{"0":5,"1":5,"2":2})
    def test_earliest_ties(self):
        a=fixture("0! 0? #5 1! 1? #10",extra="$var wire 1 ? r $end")
        b=fixture("0! 0? #10",extra="$var wire 1 ? r $end")
        self.assertEqual(localize(compare(a,b))["earliest_signals"],["top.q","top.r"])
    def test_per_case_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);m=p/"m.json";m.write_text(json.dumps({"cases":[{"id":"missing","expected":"none.vcd","actual":"none.vcd"}]}))
            r=run(m,p/"out");self.assertEqual(r["counts"]["error"],1)
    def test_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);m=p/"m.json";m.write_text(json.dumps({"cases":[{"id":"unsafe","expected":"../other.vcd","actual":"none.vcd"}]}))
            r=run(m,p/"out");self.assertIn("within manifest",r["cases"][0]["error"])
    def test_duplicate_and_invalid_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);m=p/"m.json";c={"id":"same","actual":"a","expected":"b"}
            for cases in [[c,c],[dict(c,id="../escape")]]:
                m.write_text(json.dumps({"cases":cases}))
                with self.assertRaises(VcdError):run(m,p/"out")
    def test_stale_output_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/"stale").write_text("prior")
            with self.assertRaises(VcdError):run(ROOT/"examples/regression.json",tmp)
if __name__=="__main__":unittest.main()
