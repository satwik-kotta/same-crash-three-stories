"""Same crash, three stories.

Reads NHTSA Standing General Order 2021-01 ADS crash reports, finds crashes that
were reported by more than one company, and measures where the companies'
accounts of the same crash agree, disagree, or go silent.

Run from the repo root:  python -m sgo.pipeline
"""
from __future__ import annotations

import hashlib
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs"

ERAS = {
    "2021-2025": RAW / "2021-2025" / "SGO-2021-01_Incident_Reports_ADS.csv",
    "current": RAW / "current" / "SGO-2021-01_Incident_Reports_ADS.csv",
}
SHA256 = {
    "2021-2025": "cb2b38a21e2ce5c2337dfa0cffe8d6fce5e422cf93fe4c78942eec5cf72f41ba",
    "current": "326809a7d3753dfd573c3a1ae4084eb3b18587970d083d589fa6fb0b5e9181f7",
}

COMPARE_FIELDS = [
    "Highest Injury Severity Alleged",
    "Crash With",
    "SV Precrash Speed (MPH)",
    "SV Pre-Crash Movement",
    "CP Pre-Crash Movement",
    "Lighting",
    "Incident Time (24:00)",
    "Within ODD?",
]
SEVERITY_RANK = {
    "No Injuries Reported": 0,
    "Minor": 1,
    "Moderate": 2,
    "Serious": 3,
    "Fatality": 4,
}
BRACKET = re.compile(r"\[[^\]]*\]")
WORD = re.compile(r"[A-Za-z]{2,}")
POINTER = re.compile(
    r"duplicate of the redacted public copy|^\s*See \S+ report", re.IGNORECASE
)


# ---------------------------------------------------------------- loading
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(era: str, verify: bool = True) -> pd.DataFrame:
    path = ERAS[era]
    if verify and sha256(path) != SHA256[era]:
        raise ValueError(f"{path} does not match the recorded NHTSA checksum")
    df = pd.read_csv(path, low_memory=False, encoding_errors="replace")
    df = df[df["Report Type"] != "No New or Updated Incident Reports"].copy()
    df["era"] = era
    return df


def latest(df: pd.DataFrame) -> pd.DataFrame:
    """Keep the newest version of every Report ID."""
    return (
        df.sort_values(["Report ID", "Report Version"])
        .groupby("Report ID", as_index=False)
        .tail(1)
        .reset_index(drop=True)
    )


# ---------------------------------------------------------------- narratives
def readable_words(text) -> int:
    if not isinstance(text, str):
        return 0
    return len(WORD.findall(BRACKET.sub("", text)))


def narrative_kind(text) -> str:
    """describes: tells what happened. pointer: refers to another report.
    hidden: little or nothing left after redaction."""
    if isinstance(text, str) and POINTER.search(text):
        return "pointer"
    return "describes" if readable_words(text) >= 15 else "hidden"


TIME = re.compile(r"^(\d{1,2}):(\d{2})$")


def norm(v) -> str:
    """Compare values, not formatting: 9:04 equals 09:04, 7 equals 7.0."""
    if pd.isna(v):
        return ""
    s = str(v).strip().upper()
    m = TIME.match(s)
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2)}"
    try:
        return str(float(s))
    except ValueError:
        return " ".join(s.split())


# ---------------------------------------------------------------- linking
def linked_groups(rep: pd.DataFrame) -> pd.DataFrame:
    """Reports that share a non blank Same Incident ID with at least one other."""
    sid = rep["Same Incident ID"].astype("string").str.strip()
    ok = sid.notna() & (sid != "")
    rep = rep.assign(sid=sid)
    counts = rep.loc[ok, "sid"].value_counts()
    keep = ok & rep["sid"].map(counts).ge(2)
    out = rep[keep].copy()
    out["parties"] = out.groupby("sid")["Reporting Entity"].transform(
        lambda s: " + ".join(sorted(set(s)))
    )
    out["kind"] = out["Narrative"].map(narrative_kind)
    return out


GAP = re.compile(r"^(|UNKNOWN.*|.*REDACTED.*|NAN|OTHER, SEE NARRATIVE)$")


def compare_values(values) -> str:
    """same: every report gives one value. conflict: two real values differ.
    gap: they differ only because a report left it blank, unknown or redacted."""
    v = [norm(x) for x in values]
    if len(set(v)) == 1:
        return "same"
    real = {x for x in v if not GAP.match(x)}
    return "conflict" if len(real) > 1 else "gap"


def field_agreement(groups: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for f in COMPARE_FIELDS:
        res = groups.groupby("sid")[f].agg(compare_values)
        rows.append(
            {
                "field": f,
                "crashes": len(res),
                "conflict": int((res == "conflict").sum()),
                "gap": int((res == "gap").sum()),
            }
        )
    t = pd.DataFrame(rows)
    t["conflict_pct"] = (100 * t["conflict"] / t["crashes"]).round(1)
    t["gap_pct"] = (100 * t["gap"] / t["crashes"]).round(1)
    return t.sort_values("conflict_pct", ascending=False).reset_index(drop=True)


def disagreement_cases(groups: pd.DataFrame) -> pd.DataFrame:
    """Every crash where linked reports give two different real values."""
    rows = []
    for f in COMPARE_FIELDS:
        for sid, g in groups.groupby("sid"):
            if compare_values(g[f]) == "conflict":
                rows.append(
                    {
                        "sid": sid,
                        "field": f,
                        "month": g["Incident Date"].iloc[0],
                        "city": g["City"].iloc[0],
                        "accounts": " | ".join(
                            f"{e}: {v}" for e, v in zip(g["Reporting Entity"], g[f])
                        ),
                    }
                )
    return pd.DataFrame(rows)


def operator_flag(groups: pd.DataFrame) -> pd.Series:
    key = lambda s: s.astype(str).str.lower().str.replace(r"[^a-z]", "", regex=True).str[:5]
    return key(groups["Reporting Entity"]) == key(groups["Operating Entity"])


def who_tells_the_story(groups: pd.DataFrame) -> pd.DataFrame:
    g = groups.assign(is_operator=operator_flag(groups), tells=groups["kind"].eq("describes"))
    rows = []
    for sid, x in g.groupby("sid"):
        op = x.loc[x.is_operator, "tells"].any()
        other = x.loc[~x.is_operator, "tells"].any()
        who = "both" if op and other else "operator only" if op else "other party only" if other else "neither"
        rows.append({"sid": sid, "parties": x["parties"].iloc[0], "who": who})
    return pd.DataFrame(rows)


def narrative_similarity(groups: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for sid, x in groups.groupby("sid"):
        x = x[x["kind"] == "describes"]
        if len(x) < 2:
            continue
        a, b = x["Narrative"].iloc[0], x["Narrative"].iloc[1]
        rows.append(
            {
                "sid": sid,
                "parties": x["parties"].iloc[0],
                "similarity": round(SequenceMatcher(None, a, b).ratio(), 3),
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- revisions
def severity_revisions(df: pd.DataFrame) -> pd.DataFrame:
    """Compare the first and the latest version of every report filed more than once."""
    s = df.sort_values(["Report ID", "Report Version"])
    first = s.groupby("Report ID").head(1).set_index("Report ID")
    last = s.groupby("Report ID").tail(1).set_index("Report ID")
    multi = s.groupby("Report ID").size()
    ids = multi[multi > 1].index
    f = "Highest Injury Severity Alleged"
    t = pd.DataFrame(
        {
            "entity": last.loc[ids, "Reporting Entity"],
            "first": first.loc[ids, f],
            "last": last.loc[ids, f],
        }
    )
    a, b = t["first"].map(SEVERITY_RANK), t["last"].map(SEVERITY_RANK)
    t["change"] = "same"
    t.loc[b > a, "change"] = "raised"
    t.loc[b < a, "change"] = "lowered"
    t.loc[(t["first"] != t["last"]) & (a.isna() | b.isna()), "change"] = "to or from Unknown"
    return t.reset_index()


# ---------------------------------------------------------------- redaction
def redaction_by_entity(rep: pd.DataFrame, min_reports: int = 8) -> pd.DataFrame:
    t = rep.assign(
        hidden=rep["Narrative"].fillna("").str.contains(r"REDACTED|CONFIDENTIAL", case=False),
        words=rep["Narrative"].map(readable_words),
    )
    out = t.groupby(["era", "Reporting Entity"]).agg(
        reports=("Report ID", "size"),
        redacted_pct=("hidden", "mean"),
        median_words=("words", "median"),
    )
    out["redacted_pct"] = (100 * out["redacted_pct"]).round(1)
    return out[out["reports"] >= min_reports].reset_index().sort_values(
        ["era", "reports"], ascending=[True, False]
    )


# ---------------------------------------------------------------- run
def run() -> dict:
    OUT.mkdir(exist_ok=True)
    raw = {e: load(e) for e in ERAS}
    rep = {e: latest(d) for e, d in raw.items()}
    groups = {e: linked_groups(r) for e, r in rep.items()}
    g = groups["2021-2025"]

    agree = field_agreement(g)
    cases = disagreement_cases(g)
    story = who_tells_the_story(g)
    sim = narrative_similarity(g)
    sev = severity_revisions(raw["2021-2025"])
    red = redaction_by_entity(pd.concat(rep.values()))

    pairs = g.groupby("sid")["parties"].first().value_counts().rename_axis("parties").reset_index(name="crashes")
    story_tab = pd.crosstab(story["parties"], story["who"]).reset_index()

    for name, t in {
        "field_agreement": agree,
        "disagreement_cases": cases,
        "who_tells_the_story": story_tab,
        "narrative_similarity": sim,
        "severity_revisions": sev,
        "redaction_by_entity": red,
        "linked_pairs": pairs,
    }.items():
        t.to_csv(OUT / f"{name}.csv", index=False)

    sev_counts = sev["change"].value_counts().to_dict()
    summary = {
        "reports_latest": {e: int(len(r)) for e, r in rep.items()},
        "linked_crashes": {e: int(x["sid"].nunique()) for e, x in groups.items()},
        "linked_reports": {e: int(len(x)) for e, x in groups.items()},
        "who_tells_the_story": story["who"].value_counts().to_dict(),
        "median_similarity_waymo_transdev": float(
            sim.loc[sim["parties"] == "Transdev Alternative Services + Waymo LLC", "similarity"].median()
        ),
        "reports_revised": int(len(sev)),
        "severity_changes": {k: int(v) for k, v in sev_counts.items()},
        "field_conflict_pct": dict(zip(agree["field"], agree["conflict_pct"])),
        "field_gap_pct": dict(zip(agree["field"], agree["gap_pct"])),
        "disagreement_cases": int(len(cases)),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
