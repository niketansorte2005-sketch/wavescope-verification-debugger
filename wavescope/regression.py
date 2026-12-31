"""Batch regression workbench: compare cases, localize divergent bits, and rank recurring symptoms."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re
import sys
from .vcd import read, time_fs, VcdError
from .compare import compare
from .report import write, duration, esc

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")

def _path(root, name):
    if not isinstance(name,str) or not name:
        raise VcdError("trace path must be a non-empty relative string")
    target=(root/name).resolve()
    if Path(name).is_absolute() or not target.is_relative_to(root):
        raise VcdError("trace path must stay within manifest directory")
    return target

def _validate_case(case):
    if not isinstance(case,dict) or not isinstance(case.get("id"),str) or not ID.fullmatch(case["id"]):
        raise VcdError("each case requires a safe unique id")
    if not {"expected","actual"} <= case.keys():
        raise VcdError("each case needs expected and actual paths")
    if "signals" in case and (not isinstance(case["signals"],list) or not case["signals"] or not all(isinstance(v,str) and v for v in case["signals"])):
        raise VcdError("signals must be a nonempty string array")
    if not isinstance(case.get("mapping",{}),dict) or not all(isinstance(k,str) and k and isinstance(v,str) and v for k,v in case.get("mapping",{}).items()):
        raise VcdError("mapping must contain signal name pairs")
    for field in ("start","end"):
        if field in case and not isinstance(case[field],str):raise VcdError(f"{field} must be an integer duration string")

def localize(result):
    """Find first mismatching signal(s), per-class and per-bit mismatch time.
    Bit indices are relative to the rightmost bit, not VCD range labels.
    """
    first=result["first_divergence_fs"]
    suspects=[]
    details=[]
    for p in result["signals"]:
        if p["status"] in ("missing_signal","width_mismatch"):
            details.append({"signal":p["expected"],"status":p["status"],"bit_mismatch_fs":{},"reason_fs":{}})
            continue
        if p["status"]=="match":continue
        if p["first_divergence_fs"]==first:suspects.append(p["expected"])
        by_bit=Counter();reasons=Counter()
        for s in p["segments"]:
            if s["reason"]=="match":continue
            dt=s["end_fs"]-s["start_fs"]
            reasons[s["reason"]]+=dt
            for i,(a,b) in enumerate(zip(reversed(s["expected"]),reversed(s["actual"]))):
                if a!=b:by_bit[str(i)]+=dt
        details.append({"signal":p["expected"],"status":p["status"],"first_divergence_fs":p["first_divergence_fs"],
                        "mismatch_fs":p["mismatch_fs"],"bit_mismatch_fs":dict(by_bit),"reason_fs":dict(reasons)})
    return {"first_divergence_fs":first,"earliest_signals":sorted(suspects),"signal_details":details}

def run(manifest_path,output):
    manifest_path=Path(manifest_path).resolve();root=manifest_path.parent
    data=json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data,dict) or not isinstance(data.get("cases"),list) or not 1<=len(data["cases"])<=1000:
        raise VcdError("manifest needs 1–1000 cases")
    ids=set()
    for case in data["cases"]:
        _validate_case(case)
        if case["id"] in ids:raise VcdError("duplicate case id")
        ids.add(case["id"])
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    # Refuse stale cases, so a rerun cannot display old evidence under a new result.
    if any(output.iterdir()):raise VcdError("regression output directory must be empty")
    cases=[]
    aggregate=defaultdict(lambda:{"failing_cases":0,"first_cases":0,"total_mismatch_fs":0,"mapping_errors":0,"bits":Counter()})
    counts=Counter()
    for case in data["cases"]:
        cid=case["id"]
        try:
            r=compare(read(_path(root,case["expected"])),read(_path(root,case["actual"])),
                      case.get("signals"),case.get("mapping"),time_fs(case.get("start","0fs")),time_fs(case["end"]) if "end" in case else None)
            write(r,output/cid)
            triage=localize(r)
            entry={"id":cid,"status":r["result"],"report":f"{cid}/report.html","triage":triage}
            for item in triage["signal_details"]:
                a=aggregate[item["signal"]]
                a["failing_cases"]+=1
                if item["status"]!="mismatch":a["mapping_errors"]+=1;continue
                a["total_mismatch_fs"]+=item["mismatch_fs"]
                if item["signal"] in triage["earliest_signals"]:a["first_cases"]+=1
                a["bits"].update(item["bit_mismatch_fs"])
        except (VcdError,OSError,UnicodeError) as e:
            entry={"id":cid,"status":"error","error":str(e)}
        counts[entry["status"]]+=1;cases.append(entry)
    ranking=[{"signal":name,**entry,"bits":dict(entry["bits"])} for name,entry in aggregate.items()]
    ranking.sort(key=lambda a:(-a["first_cases"],-a["failing_cases"],-a["total_mismatch_fs"],a["signal"]))
    summary={"counts":{k:counts[k] for k in ("pass","fail","error")},"cases":cases,"triage":ranking,
             "policy":"Rank recurring symptoms by earliest-divergence count, failing-case count, then sum of mismatch durations. This is localization, not causal proof."}
    (output/"regression.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    (output/"overview.svg").write_text(overview_svg(summary),encoding="utf-8")
    (output/"index.html").write_text(overview_html(summary),encoding="utf-8")
    return summary

def overview_svg(summary):
    cases=summary["cases"];rank=summary["triage"];height=132+60*len(cases)+44*len(rank)+55
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="{height}" viewBox="0 0 1100 {height}" role="img" aria-label="Regression case results and recurring signal symptoms"><rect width="1100" height="{height}" rx="16" fill="#102233"/><g fill="#e6f2f5" font-family="Arial,sans-serif">',
        '<text x="34" y="40" font-size="25" font-weight="bold">WaveScope | Regression triage</text>']
    c=summary["counts"]
    out.append(f'<text x="34" y="77" font-size="18" fill="#a1c5d6">{c["pass"]} pass   /   {c["fail"]} fail   /   {c["error"]} error</text>')
    for i,case in enumerate(cases):
        y=95+i*60;st=case["status"];color={"pass":"#70e4b4","fail":"#ff9fa4","error":"#edc375"}[st]
        first=case.get("triage",{}).get("first_divergence_fs")
        sig=", ".join(case.get("triage",{}).get("earliest_signals",[])) or "—"
        out.append(f'<rect x="34" y="{y}" width="1032" height="48" rx="7" fill="#1e394a"/><text x="51" y="{y+29}" font-size="15" font-weight="bold">{esc(case["id"])}</text><text x="355" y="{y+29}" fill="{color}" font-size="16" font-weight="bold">{st.upper()}</text><text x="490" y="{y+29}" font-size="14">{esc(duration(first))}</text><text x="650" y="{y+29}" font-size="14">{esc(sig[:47])}</text>')
    y=125+60*len(cases)
    out.append(f'<text x="34" y="{y}" font-size="19" font-weight="bold">Recurring symptoms • earliest failure first</text>')
    for i,r in enumerate(rank):
        yy=y+20+i*44
        out.append(f'<text x="34" y="{yy+25}" font-size="14">{esc(r["signal"][:40])}</text><rect x="340" y="{yy+6}" width="{r["failing_cases"]*580/max(1,len(cases)):.1f}" height="24" rx="6" fill="#4ca9a2"/><text x="936" y="{yy+25}" font-size="14">{r["failing_cases"]} case(s)</text>')
    out.append('</g></svg>\n');return "\n".join(out)

def overview_html(summary):
    rows=[];rank_rows=[]
    for c in summary["cases"]:
        t=c.get("triage",{});link=f'<a href="{esc(c["report"])}">Waveform report</a>' if "report" in c else esc(c.get("error",""))
        rows.append(f'<tr><td>{esc(c["id"])}</td><td>{esc(c["status"])}</td><td>{esc(duration(t.get("first_divergence_fs")))}</td><td>{esc(", ".join(t.get("earliest_signals",[])))}</td><td>{link}</td></tr>')
    for r in summary["triage"]:
        bits=", ".join(f'b{k}: {duration(v)}' for k,v in sorted(r["bits"].items(),key=lambda x:int(x[0])))
        rank_rows.append(f'<tr><td>{esc(r["signal"])}</td><td>{r["first_cases"]}</td><td>{r["failing_cases"]}</td><td>{esc(duration(r["total_mismatch_fs"]))}</td><td>{esc(bits or "—")}</td><td>{r["mapping_errors"]}</td></tr>')
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WaveScope regression workbench</title><style>body{max-width:1150px;margin:2rem auto;padding:0 1rem;font:16px/1.6 system-ui;background:#eef4f7;color:#183446}table{border-collapse:collapse;width:100%;background:white;overflow-wrap:anywhere}td,th{padding:.65rem;border:1px solid #c9dbe3;text-align:left}th{background:#17394a;color:white}img{width:100%;height:auto;border-radius:12px}.scroll{overflow-x:auto}</style><h1>Verification regression workbench</h1><p>Compare cases, localize divergent signal bits and review recurring symptoms. This ranks evidence, not root causes.</p><img src="overview.svg" alt="Regression case status and earliest divergent signals"><h2>Case reports</h2><div class="scroll"><table><tr><th>Case</th><th>Result</th><th>First divergence</th><th>Earliest signals</th><th>Evidence</th></tr>"""+"".join(rows)+"""</table></div><h2>Recurring signal-level symptoms</h2><div class="scroll"><table><tr><th>Signal</th><th>Earliest in cases</th><th>Failing cases</th><th>Total disagreement</th><th>Relative bit durations (LSB = 0)</th><th>Mapping errors</th></tr>"""+"".join(rank_rows)+"</table></div><p><a href='regression.json'>Structured output for a CI pipeline</a>. Summed mismatch time is across cases, not elapsed simulation time.</p></html>\n"

def main(argv=None):
    p=argparse.ArgumentParser(description="Run a manifest of VCD regression cases.")
    p.add_argument("manifest");p.add_argument("--output",default="regression-output")
    a=p.parse_args(argv)
    try:
        s=run(a.manifest,a.output)
        c=s["counts"];print(f'{c["pass"]} pass, {c["fail"]} fail, {c["error"]} error; {a.output}/index.html')
        return 2 if c["error"] else 1 if c["fail"] else 0
    except (ValueError,OSError,UnicodeError) as e:
        print(f"WaveScope regression: {e}",file=sys.stderr);return 2
if __name__=="__main__":raise SystemExit(main())
