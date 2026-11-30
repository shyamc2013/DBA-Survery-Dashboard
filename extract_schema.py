"""Read the questionnaire (ground truth) and write survey_schema.json. Wording is copied verbatim from the Word file."""
import json, re, sys
import docx

SRC = sys.argv[1] if len(sys.argv) > 1 else "Dairy_Questionnaire_Final_DRAFT_2026_Updated.docx"
d = docx.Document(SRC)


def cells(row):
    out, prev = [], None
    for c in row.cells:
        if c._tc is not prev:
            out.append(c.text.strip())
        prev = c._tc
    return out


def options(txt):
    if "☐" not in txt:
        return None
    parts = [p.strip() for p in txt.split("☐")[1:]]
    return [re.sub(r"\s+", " ", p) for p in parts if p.strip()]


items, section = [], None
for ti, t in enumerate(d.tables):
    rows = [cells(r) for r in t.rows]
    for r in rows:
        first = r[0] if r[0] else (r[1] if len(r) > 1 else "")
        if first.startswith("SECTION"):
            section = re.sub(r"\s+", " ", first.split("[")[0].replace("\n", " ")).strip()
            section = section.replace("SECTION 2: Balance Sheet & Income Statement Data- DBA Inputs", "SECTION 2: Balance Sheet & Income Statement Data- DBA Inputs")
            continue
        if ti == 1:
            if r[0].startswith("Financial item"):
                continue
            items.append(dict(table=ti, section=section, question=r[0], description=r[1] if len(r) > 1 else "", options=options(r[2]) if len(r) > 2 else None,
                              exact_label=r[3] if len(r) > 3 else "", raw=r[2] if len(r) > 2 else ""))
        elif ti == 4:
            if r[0] in ("Criterion", "Total"):
                continue
            items.append(dict(table=ti, section=section, question=r[0], type=r[1], weight_example=r[2], interpretation=r[3], scale=r[4]))
        elif ti == 5:
            items.append(dict(table=ti, section="SECTION 4: MCDA Criterion Importance", question="Cross-check A- Top 3 priorities: " + r[0], options=None, raw=r[1]))
        elif ti == 6:
            if r[0] == "Criterion":
                continue
            items.append(dict(table=ti, section=section, question=r[0], q1=r[1], q2=r[2], q3=r[3], scale=r[4]))
        else:
            if len(r) < 2:
                continue
            items.append(dict(table=ti, section=section, question=r[0], options=options(r[1]), raw=r[1]))
json.dump(items, open("survey_schema.json", "w"), indent=1, ensure_ascii=False)
for i in items:
    print(i["table"], "|", i["section"][:14], "|", i["question"][:70], "|", i.get("options") or i.get("raw", "")[:40] or i.get("scale"))
