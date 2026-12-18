"""Build docs/index.html (GitHub Pages) from the pipeline outputs.

Run from the repo root after the pipeline:  python -m sgo.site
"""
from __future__ import annotations

import html
import json

import pandas as pd

from .pipeline import OUT, ROOT

DOCS = ROOT / "docs"
E = html.escape
SHORT = {
    "Toyota Motor Engineering & Manufacturing": "Toyota",
    "General Motors, LLC": "GM",
    "Transdev Alternative Services": "Transdev",
    "Hyundai Motor America": "Hyundai",
    "Ford Motor Company": "Ford",
    "PACCAR Incorporated": "PACCAR",
}


def short(name: str) -> str:
    parts = []
    for n in str(name).split(" + "):
        n = SHORT.get(n, n)
        for suf in [", LLC", " LLC", ", Inc.", " Inc.", " CORP", " Operations"]:
            n = n.replace(suf, "")
        parts.append(n)
    if len(parts) == 1 and len(str(name).split(" + ")) == 1:
        return parts[0]
    return " + ".join(parts)


def hbars(rows, series, max_value, unit="%", width=560):
    """rows: list of (label, [values per series]). series: list of (name, css var)."""
    bar_h, gap, group_gap, label_w = 12, 2, 14, 210
    plot_w = width - label_w - 60
    h = sum(len(series) * (bar_h + gap) + group_gap for _ in rows) + 10
    out = [f'<svg viewBox="0 0 {width} {h}" role="img" class="chart">']
    y = 4
    for label, vals in rows:
        gh = len(series) * (bar_h + gap) - gap
        out.append(
            f'<text x="{label_w - 8}" y="{y + gh / 2 + 4}" text-anchor="end" class="lab">{E(label)}</text>'
        )
        for (name, var), v in zip(series, vals):
            if v is None:
                out.append(f'<text x="{label_w + 5}" y="{y + bar_h - 2}" class="val">no reports</text>')
                y += bar_h + gap
                continue
            w = max(2, plot_w * v / max_value) if v else 0
            tip = f"{label} · {name}: {v:g}{unit}"
            out.append(
                f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" rx="3" '
                f'fill="var({var})" data-tip="{E(tip)}"/>'
                f'<rect x="{label_w}" y="{y - 1}" width="{plot_w + 50}" height="{bar_h + 2}" '
                f'fill="transparent" data-tip="{E(tip)}"/>'
                f'<text x="{label_w + w + 5}" y="{y + bar_h - 2}" class="val">{v:g}{unit}</text>'
            )
            y += bar_h + gap
        y += group_gap - gap
    out.append(f'<line x1="{label_w}" x2="{label_w}" y1="0" y2="{h}" class="axis"/></svg>')
    return "".join(out)


def stacked(rows, cats, width=560):
    """100% stacked horizontal bars. rows: (label, total, [counts]). cats: (name, var)."""
    bar_h, step, label_w = 16, 26, 200
    plot_w = width - label_w - 40
    h = len(rows) * step + 6
    out = [f'<svg viewBox="0 0 {width} {h}" role="img" class="chart">']
    for i, (label, total, counts) in enumerate(rows):
        y = 4 + i * step
        out.append(f'<text x="{label_w - 8}" y="{y + 12}" text-anchor="end" class="lab">{E(label)}</text>')
        x = label_w
        for (name, var), c in zip(cats, counts):
            if not c:
                continue
            w = plot_w * c / total
            tip = f"{label} · {name}: {c} of {total}"
            out.append(
                f'<rect x="{x:.1f}" y="{y}" width="{max(w - 2, 1):.1f}" height="{bar_h}" rx="3" '
                f'fill="var({var})" data-tip="{E(tip)}"/>'
            )
            x += w
        out.append(f'<text x="{label_w + plot_w + 6}" y="{y + 12}" class="val">n={total}</text>')
    out.append("</svg>")
    return "".join(out)


def table(df, cols=None):
    df = df if cols is None else df[cols]
    head = "".join(f"<th>{E(str(c))}</th>" for c in df.columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{E(str(v))}</td>" for v in r) + "</tr>" for r in df.itertuples(index=False)
    )
    return f'<div class="tw"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def legend(items):
    return '<div class="legend">' + "".join(
        f'<span><i style="background:var({v})"></i>{E(n)}</span>' for n, v in items
    ) + "</div>"


def build():
    s = json.loads((OUT / "summary.json").read_text())
    agree = pd.read_csv(OUT / "field_agreement.csv")
    story = pd.read_csv(OUT / "who_tells_the_story.csv")
    red = pd.read_csv(OUT / "redaction_by_entity.csv")
    sev = pd.read_csv(OUT / "severity_revisions.csv")
    cases = pd.read_csv(OUT / "disagreement_cases.csv")

    field_names = {
        "Highest Injury Severity Alleged": "Injury severity",
        "Crash With": "Crash partner",
        "SV Precrash Speed (MPH)": "AV speed",
        "SV Pre-Crash Movement": "AV movement",
        "CP Pre-Crash Movement": "Other party movement",
        "Lighting": "Lighting",
        "Incident Time (24:00)": "Time of crash",
        "Within ODD?": "Inside design domain (ODD)",
    }
    ser = [("Real conflict", "--s1"), ("One side blank, unknown or redacted", "--s2")]
    agree = agree.sort_values("gap_pct", ascending=False)
    chart_fields = hbars(
        [(field_names[f], [c, g]) for f, c, g in zip(agree.field, agree.conflict_pct, agree.gap_pct)],
        ser,
        max_value=50,
    )

    cats = [("Both describe it", "--s1"), ("Only the operator describes it", "--s2"), ("Neither", "--s3"), ("Only the other party", "--s4")]
    cols = ["both", "operator only", "neither", "other party only"]
    for c in cols:
        if c not in story:
            story[c] = 0
    story["total"] = story[cols].sum(axis=1)
    top = story[story.total >= 4].sort_values("total", ascending=False)
    chart_story = stacked([(short(r.parties) if " + " in r.parties else short(r.parties) + " (two own reports)", r.total, [getattr(r, c.replace(" ", "_")) if False else r[c] for c in cols])
                           for _, r in top.iterrows()], cats)

    piv = red.pivot_table(index="Reporting Entity", columns="era", values="redacted_pct")
    piv = piv.loc[red.groupby("Reporting Entity")["reports"].sum().sort_values(ascending=False).index]
    piv = piv.head(14)
    chart_red = hbars(
        [(short(e), [None if pd.isna(v) else v for v in (r.get("2021-2025"), r.get("current"))]) for e, r in piv.iterrows()],
        [("Jun 2021 to Jun 2025", "--s1"), ("Jun 2025 onward", "--s2")],
        max_value=100,
    )

    sev_tab = sev[sev.change != "same"].groupby(["entity", "first", "last", "change"]).size().reset_index(name="reports")
    sev_tab = sev_tab[sev_tab["first"] != sev_tab["last"]].sort_values("reports", ascending=False)
    sc = s["severity_changes"]

    cases = cases.assign(field=cases.field.map(field_names))
    pairs = pd.read_csv(OUT / "linked_pairs.csv")
    w = s["who_tells_the_story"]

    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Same crash, three stories · NHTSA autonomous vehicle crash reports</title>
<style>
.viz-root{{color-scheme:light;--surface-1:#fff;--surface-2:#f6f6f4;--text-primary:#191919;--text-secondary:#666;--rule:#e2e2de;
--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600}}
@media (prefers-color-scheme:dark){{.viz-root{{color-scheme:dark;--surface-1:#191919;--surface-2:#222;--text-primary:#efefef;--text-secondary:#9c9c9c;--rule:#333;
--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05}}}}
body{{margin:0;background:var(--surface-1);color:var(--text-primary);font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:820px;margin:0 auto;padding:40px 22px 80px}}
h1{{font-size:30px;margin:0 0 6px}} h2{{font-size:20px;margin:44px 0 8px}}
.sub{{color:var(--text-secondary);margin:0 0 26px}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:22px 0}}
.tile{{background:var(--surface-2);border-radius:10px;padding:14px 16px}}
.tile b{{display:block;font-size:30px;line-height:1.1}} .tile span{{color:var(--text-secondary);font-size:13px}}
.chart{{width:100%;height:auto;font-size:12px}} .lab{{fill:var(--text-primary)}} .val{{fill:var(--text-secondary)}}
.axis{{stroke:var(--rule)}}
.legend{{display:flex;flex-wrap:wrap;gap:14px;font-size:13px;color:var(--text-secondary);margin:6px 0 10px}}
.legend i{{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:-1px}}
.tw{{overflow-x:auto;max-height:420px;border:1px solid var(--rule);border-radius:8px}}
table{{border-collapse:collapse;font-size:13px;width:100%}} th,td{{text-align:left;padding:6px 10px;border-bottom:1px solid var(--rule);vertical-align:top}}
th{{position:sticky;top:0;background:var(--surface-2)}}
details{{margin-top:10px}} summary{{cursor:pointer;color:var(--text-secondary);font-size:13px}}
.note{{color:var(--text-secondary);font-size:13px}}
#tip{{position:fixed;pointer-events:none;background:var(--text-primary);color:var(--surface-1);font-size:12px;padding:5px 8px;border-radius:6px;opacity:0;transition:opacity .1s}}
a{{color:var(--s1)}}
</style></head><body class="viz-root"><main>
<h1>Same crash, three stories</h1>
<p class="sub">When two companies file a federal report on the same autonomous vehicle crash, do their accounts match? An analysis of NHTSA Standing General Order 2021-01 crash reports for automated driving systems.</p>

<div class="tiles">
<div class="tile"><b>{s['linked_crashes']['2021-2025']}</b><span>crashes reported by two or more companies, Jun 2021 to Jun 2025 ({s['linked_reports']['2021-2025']} reports)</span></div>
<div class="tile"><b>{s['linked_crashes']['current']}</b><span>such crash after the June 2025 rule change ({s['reports_latest']['current']:,} reports total)</span></div>
<div class="tile"><b>{w.get('operator only', 0)}</b><span>dual reported crashes where only the operating company actually describes what happened</span></div>
<div class="tile"><b>{s['field_gap_pct']['Within ODD?']:.0f}%</b><span>of dual reported crashes where one side leaves the design domain question blank, unknown or redacted</span></div>
</div>

<h2>The checkboxes agree. The silences do not.</h2>
<p>Across the {s['linked_crashes']['2021-2025']} crashes with two or more reports, the structured fields almost never give two different real answers. No field conflicts in more than {agree.conflict_pct.max():.1f}% of crashes. What differs is what each company chooses to leave out. Whether the vehicle was operating inside its design domain is answered by one side and left unknown or redacted by the other in {s['field_gap_pct']['Within ODD?']:.1f}% of cases.</p>
{legend(ser)}{chart_fields}
<details><summary>Table view</summary>{table(agree.assign(field=agree.field.map(field_names)))}</details>

<h2>Who actually tells the story</h2>
<p>A report "describes" the crash when its narrative has at least 15 readable words after redaction and is not a pointer to another filing. In {w.get('both', 0)} crashes both parties describe it. In {w.get('operator only', 0)} only the operating company does. Every one of the {int(story.loc[story.parties.eq('Cruise LLC + General Motors, LLC'), 'total'].sum())} Cruise and GM pairs works this way, because GM files a duplicate of Cruise's redacted public copy. Argo and Ford pairs are the opposite problem, with {int(story.loc[story.parties.eq('Argo AI + Ford Motor Company'), 'neither'].sum())} crashes where neither narrative survives redaction.</p>
{legend(cats)}{chart_story}
<details><summary>Table view</summary>{table(story[['parties'] + cols + ['total']].sort_values('total', ascending=False))}</details>
<p class="note">Waymo and its fleet operator Transdev file near copies of the same text. Median character similarity between their narratives is {s['median_similarity_waymo_transdev']:.2f}.</p>

<h2>Redaction depends on who is writing</h2>
<p>Share of each company's latest reports whose narrative contains a confidential business information redaction. Companies with at least 8 reports in an era.</p>
{legend([("Jun 2021 to Jun 2025", "--s1"), ("Jun 2025 onward", "--s2")])}{chart_red}
<details><summary>Table view</summary>{table(red)}</details>

<h2>The first report is not the final word</h2>
<p>{s['reports_revised']} reports were refiled at least once. Injury severity was raised in {sc.get('raised', 0)}, lowered in {sc.get('lowered', 0)}, and moved to or from Unknown in {sc.get('to or from Unknown', 0)}. Two Tempe filings first listed a fatality that the narrative shows was a small animal, later corrected to no injuries.</p>
{table(sev_tab)}

<h2>Every real conflict</h2>
<p>The {len(cases)} field values where two reports on the same crash give two different real answers. Formatting differences such as 9:04 against 09:04 are not counted.</p>
{table(cases, ['month', 'city', 'field', 'accounts'])}

<h2>Method and limits</h2>
<ul>
<li>Source: NHTSA SGO 2021-01 incident reports for ADS vehicles, archive (Jun 2021 to Jun 2025) and current (from Jun 2025) files, verified against sha256 checksums in <code>data/PROVENANCE.md</code>.</li>
<li>Each Report ID is reduced to its latest version. Crashes are linked with NHTSA's own Same Incident ID. One group with a blank ID was dropped. A search for unlinked duplicates (same vehicle, month, city, within five minutes) found none.</li>
<li>Dates are month level and no report carries a usable street address or coordinates, so crashes cannot be matched to police or news records.</li>
<li>"Describes" is a word count rule, not a reading of content. Narratives are compared by character similarity only.</li>
<li>These are company allegations made under a reporting order. They are not findings of fault.</li>
</ul>
<p class="note">Linked pairs by company: {', '.join(f'{r.parties} ({r.crashes})' for r in pairs.head(6).itertuples())}. Code and data on <a href="https://github.com/satwik-kotta/same-crash-three-stories">GitHub</a>.</p>
</main><div id="tip"></div>
<script>
const t=document.getElementById('tip');
document.addEventListener('mousemove',e=>{{const d=e.target.closest('[data-tip]');
if(d){{t.textContent=d.dataset.tip;t.style.left=(e.clientX+12)+'px';t.style.top=(e.clientY+12)+'px';t.style.opacity=1}}else t.style.opacity=0}});
</script></body></html>"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(page)
    return DOCS / "index.html"


if __name__ == "__main__":
    print(build())
