# Same crash, three stories

When a robotaxi crashes, more than one company can be required to report it to the federal government. The fleet operator files a report, and so can the company that built the vehicle or the one that runs the driving system. This project takes every crash that was reported by two or more companies under NHTSA's Standing General Order 2021-01 and asks a simple question. **Do their accounts of the same crash match?**

**Live page:** https://satwik-kotta.github.io/same-crash-three-stories/

## What I found

- **363 crashes** between June 2021 and June 2025 were reported by two or more companies, in **742 reports**. After NHTSA's Third Amended order took effect in June 2025 this dropped to **1 crash** out of 1,745 reports, so the cross check this project relies on has almost disappeared from public data.
- **The structured fields almost never conflict.** For injury severity, crash partner, speed, movement, lighting and time, no field gives two different real answers in more than **1.1%** of crashes. Only 23 such conflicts exist in the whole archive, and every one is listed on the page.
- **The silences differ.** Whether the vehicle was operating inside its design domain (ODD) is answered by one company and left unknown or redacted by the other in **41.6%** of dual reported crashes.
- **Often only one company tells the story.** In **161** dual reported crashes only the operating company gives a readable narrative. All 148 Cruise and GM pairs work this way, because GM files a duplicate of Cruise's redacted public copy. In 7 of 17 Argo and Ford crashes, neither narrative survives redaction.
- **Waymo and its fleet operator Transdev file near copies.** Median character similarity between their narratives is 0.86.
- **Redaction depends on who is writing.** In the 2021 to 2025 archive, 93% of Cruise narratives, 100% of GM, 85% of Argo and 88% of Ford carry a confidential business information redaction, against 10% for Waymo and 4% for Transdev. Since June 2025, Tesla redacts 35% of its narratives while Waymo redacts almost none.
- **The first report is not the final word.** 357 reports were refiled. Injury severity was raised in 14, lowered in 7 and moved to or from Unknown in 14. Two Tempe filings first listed a fatality that the narrative describes as a small animal.

These are company allegations filed under a reporting order. They are not findings of fault.

## How it works

```
data/raw/          NHTSA files, unchanged, checked by sha256 (see data/PROVENANCE.md)
src/sgo/pipeline.py  load, keep latest version of each report, link by Same Incident ID,
                     compare fields, classify narratives, track revisions, measure redaction
src/sgo/site.py      build docs/index.html from outputs/
outputs/           CSV tables and summary.json produced by the pipeline
tests/             unit tests and data tests (pytest)
```

Key choices

- Each Report ID is reduced to its latest version before comparison.
- Crashes are linked with NHTSA's own Same Incident ID. One group with a blank ID is dropped. A separate search for unlinked duplicates (same vehicle, month, city and within five minutes) found none.
- A field is a **conflict** only when two reports give two different real values. Blank, Unknown, redacted and "Other, see Narrative" count as a **gap**. Formatting such as 9:04 against 09:04 is ignored.
- A narrative **describes** the crash when it keeps at least 15 readable words after redaction and is not a pointer to another filing.

## Run it

```
pip install -r requirements.txt
PYTHONPATH=src python -m sgo.pipeline   # writes outputs/
PYTHONPATH=src python -m sgo.site       # writes docs/index.html
python -m pytest -q                     # 16 tests
```

## Limits

- Incident dates are published by month only, and no report carries a usable street address or coordinates, so crashes cannot be matched to police or news records.
- The narrative rule counts words. It does not judge whether the words are informative.
- The current file is replaced by NHTSA every month. The checksum in the pipeline pins the version analysed here (retrieved 2026-11-29).

Data: US National Highway Traffic Safety Administration, Standing General Order 2021-01.
