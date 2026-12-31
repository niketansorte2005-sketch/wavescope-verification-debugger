"""Self-contained, deterministic SVG and HTML reports; no plotting dependencies."""
import html
import json
from pathlib import Path

def esc(s):
    return html.escape(str(s), quote=True)

def duration(fs):
    if fs is None:
        return "—"
    for unit, scale in (("s", 10**15), ("ms", 10**12), ("us", 10**9), ("ns", 10**6), ("ps", 10**3)):
        if fs and fs % scale == 0:
            return f"{fs//scale} {unit}"
    return f"{fs} fs"

def svg(report):
    start, end = report["window"]["start_fs"], report["window"]["end_fs"]
    width, x0, x1 = 1100, 225, 1060
    rows = report["signals"]
    height = 104 + 105 * len(rows) + 45
    xpos = lambda t: x0 + (x1-x0) * (t-start)/(end-start)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Expected versus actual digital waveform comparison">',
           f'<rect width="{width}" height="{height}" rx="12" fill="#101e2b"/>',
           '<g font-family="Arial, sans-serif" fill="#e5eef3">',
           f'<text x="24" y="34" font-size="20" font-weight="bold">WaveScope | {esc(report["result"].upper())}</text>',
           f'<text x="24" y="65" font-size="13" fill="#a9bdcb">Window: {esc(duration(start))} – {esc(duration(end))} (end excluded) | red = disagreement</text>']
    for i in range(6):
        t = start + (end-start)*i//5
        x = xpos(t)
        out.append(f'<line x1="{x:.3f}" x2="{x:.3f}" y1="82" y2="{height-45}" stroke="#2c4657"/>')
        out.append(f'<text x="{x:.3f}" y="{height-20}" fill="#a9bdcb" text-anchor="middle" font-size="12">{esc(duration(t))}</text>')
    for i,p in enumerate(rows):
        base = 87 + 105*i
        name = p["expected"]
        label = name if len(name)<27 else name[:24]+"…"
        out.append(f'<text x="24" y="{base+17}" font-size="14" font-weight="bold">{esc(label)}</text>')
        out.append(f'<text x="24" y="{base+37}" font-size="12" fill="#83e6ca">Expected</text><text x="24" y="{base+72}" font-size="12" fill="#e5c081">Actual</text>')
        if not p["segments"]:
            out.append(f'<text x="{x0}" y="{base+52}" font-size="16" fill="#ff9b9e">{esc(p["status"])}</text>')
            continue
        for segment in p["segments"]:
            a,b=xpos(segment["start_fs"]),xpos(segment["end_fs"])
            if segment["reason"]!="match":
                out.append(f'<rect x="{a:.3f}" y="{base+4}" width="{max(0,b-a):.3f}" height="85" fill="#9b3d4c" opacity=".45"><title>{esc(segment["reason"])}: {esc(duration(segment["start_fs"]))} – {esc(duration(segment["end_fs"]))}</title></rect>')
        for key,color,y in (("expected","#83e6ca",base+33),("actual","#e5c081",base+68)):
            prev_y=None
            for s in p["segments"]:
                a,b=xpos(s["start_fs"]),xpos(s["end_fs"])
                val=s[key]
                if p["width"]==1 and val in ("0","1"):
                    yy=y-10 if val=="1" else y+10
                    if prev_y is not None:
                        out.append(f'<line x1="{a:.3f}" x2="{a:.3f}" y1="{prev_y}" y2="{yy}" stroke="{color}" stroke-width="2"/>')
                    out.append(f'<path d="M {a:.3f} {yy} H {b:.3f}" stroke="{color}" stroke-width="2.5" fill="none"><title>{esc(val)}</title></path>')
                    prev_y=yy
                else:
                    out.append(f'<rect x="{a:.3f}" y="{y-11}" width="{max(0,b-a):.3f}" height="22" rx="3" fill="none" stroke="{color}"><title>{esc(val)}</title></rect>')
                    if b-a>24:
                        short=val if len(val)<=10 else val[:7]+"…"
                        out.append(f'<text x="{(a+b)/2:.3f}" y="{y+4}" text-anchor="middle" font-size="12" fill="{color}">{esc(short)}</text>')
                    prev_y=None
        out.append(f'<line x1="24" x2="{x1}" y1="{base+95}" y2="{base+95}" stroke="#2c4657"/>')
    out.append("</g></svg>")
    return "\n".join(out)+"\n"

def write(report, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output/"comparison.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    graph=svg(report)
    (output/"waveforms.svg").write_text(graph)
    rows=[]
    details=[]
    for p in report["signals"]:
        rows.append(f'<tr><td>{esc(p["expected"])}</td><td>{esc(p["actual"])}</td><td>{esc(p["status"])}</td><td>{esc(duration(p["first_divergence_fs"]))}</td><td>{esc(duration(p["mismatch_fs"]))}</td></tr>')
        for s in p["segments"]:
            if s["reason"]!="match":
                details.append(f'<tr><td>{esc(p["expected"])}</td><td>{esc(duration(s["start_fs"]))}</td><td>{esc(duration(s["end_fs"]))}</td><td>{esc(s["expected"])}</td><td>{esc(s["actual"])}</td><td>{esc(s["reason"])}</td></tr>')
    extras=", ".join(report["uncompared_actual"]) or "none"
    page=f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>WaveScope comparison</title><style>body{{margin:2rem auto;max-width:1150px;padding:0 1rem;font:16px/1.6 system-ui;color:#20333e;background:#f4f8fa}}h1,h2{{line-height:1.2}}table{{width:100%;border-collapse:collapse;background:white;overflow-wrap:anywhere}}td,th{{padding:.55rem;text-align:left;border:1px solid #cbd9df}}th{{background:#213b4a;color:white}}.graph{{overflow-x:auto}}.graph svg{{min-width:750px;width:100%;height:auto}}.result{{font-weight:bold;color:#855130}}</style><h1>WaveScope comparison — {esc(report["result"].upper())}</h1><p class="result">First value divergence: {esc(duration(report["first_divergence_fs"]))}. Mapping errors: {report["mapping_errors"]}.</p><p>Comparison uses normalized femtoseconds and a common half-open time window. X and Z are distinct; uninitialized values are X. No value is inferred for missing signals.</p><div class="graph">{graph}</div><h2>Signal summary</h2><table><thead><tr><th>Expected</th><th>Actual</th><th>Status</th><th>First divergence</th><th>Total mismatch</th></tr></thead><tbody>{''.join(rows)}</tbody></table><h2>Disagreement intervals</h2><table><thead><tr><th>Signal</th><th>Start</th><th>End (excluded)</th><th>Expected</th><th>Actual</th><th>Class</th></tr></thead><tbody>{''.join(details) or '<tr><td colspan="6">No value disagreements.</td></tr>'}</tbody></table><p>Uncompared actual signals: {esc(extras)}. Expected horizon: {esc(duration(report["expected_end_fs"]))}; actual horizon: {esc(duration(report["actual_end_fs"]))}. Only the common selected window is compared.</p><p><a href="comparison.json">Machine-readable results</a> | <a href="waveforms.svg">SVG waveform</a></p></html>"""
    (output/"report.html").write_text(page+"\n",encoding="utf-8")
