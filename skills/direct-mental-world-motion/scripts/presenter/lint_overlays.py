"""Timing and evidence checks shared by the presenter renderer and CLI."""
from fractions import Fraction
from pathlib import Path
import argparse
import json
import math
import re

LAYOUTS = {"wide":{"presenter","side","lower","visual"}, "tall":{"presenter","split","visual"}}


def write_plan(path, rows):
    parts = ["# Visual plan", "", "Each row describes one idea on the edited frame clock.", ""]
    for row in rows:
        parts += ["## " + row["object"], "", "~~~json",
                  json.dumps({k:v for k,v in row.items() if k!="approved"}, indent=2),
                  "~~~", "", "approved: " + row.get("approved",""), ""]
    Path(path).write_text("\n".join(parts), encoding="utf8")


def read_plan(path):
    chunks = Path(path).read_text(encoding="utf8").split("~~~json")[1:]
    rows = []
    for chunk in chunks:
        body, tail = chunk.split("~~~",1)
        approval = re.search(r"^approved:[ \t]*(.*)$", tail, re.M)
        rows.append(dict(json.loads(body), approved=approval[1].strip() if approval else ""))
    if not rows:
        raise ValueError("Empty visual plan")
    return rows


def lint(rows, words, *, fps, length, layout, cta_from, max_gap=6):
    """All timing inputs are frame indices. End points are exclusive."""
    rate = float(Fraction(str(fps)))
    if not rows or not words or not 0 < cta_from < length or layout not in LAYOUTS or max_gap <= 0:
        raise ValueError("Incomplete presenter project")
    vocab = set(re.findall(r"\w+", " ".join(w["word"] for w in words).casefold()))
    previous, mode, seen = 0, None, {}
    errors = []
    for i, row in enumerate(rows):
        def check(ok, message):
            if not ok:
                errors.append(f"Idea {i+1} / {message}")
        check(row.get("approved","").strip().lower() not in ("", "no","pending","false"), "missing approval")
        check(all(str(row.get(k,"")).strip() for k in ("object","mechanism","evidence","sound","turn")),
              "missing mechanism, source, sound or argument turn")
        check(row["clock"] in ("beats","run","still"), "clock")
        check(row["job"] in ("naming","proof","teaching","structure","humour","cta"), "job")
        check(row["mode"] in LAYOUTS[layout], "layout")
        check(row["claim"] in ("real","measured","drawn"), "claim")
        if row["claim"] in ("real","measured"):
            check(row["evidence"].lower() not in ("searched, none", "no search needed"),
                  "supply a source or change the claim")
            check(row["media"] == "chart" if row["claim"]=="measured" else
                  row["media"] in ("artifact_crop", "licensed_photo"), "claim and medium mismatch")
        if row.get("physical"):
            check(row["media"]=="licensed_photo" and row.get("license"), "photo rights")
        if row.get("illustrative_values"):
            check(row.get("honesty_tag"), "label illustrative values")
        if "reprise" in row:
            check(row["reprise"] in seen and row["mechanism"] != seen.get(row["reprise"]),
                  "return the object in a changed state")
        seen[row["object"]] = row["mechanism"]
        start, end = row["start"], row["end"]
        check(0 <= row["first"] <= row["beat_word"] <= row["last"] < len(words), "word indices")
        first, last = words[row["first"]], words[row["last"]]
        check(first["word"]==row["first_word"] and last["word"]==row["last_word"] and
              first["start"]==row["first_frame"] and last["end"]==row["last_frame"], "stale words")
        check(0 <= start-first["start"] <= .3*rate, "enter on trigger, no more than 300 ms late")
        check(abs(end-last["end"]) <= 1 or (row["job"]=="cta" and 0 <= end-last["end"] <= .5*rate), "exit on the last word")
        check(end-last["end"] <= 1.2*rate, "stale card")
        check(start <= row["beat"] < end and row["beat"]==words[row["beat_word"]]["start"],
              "last beat must land on its word")
        check(end-row["beat"] >= .6*rate, "leave 600 ms after the beat")
        check(start >= previous and end <= length, "overlap or overrun")
        check(start-previous <= rate*max_gap, "visual gap")
        check(set(re.findall(r"\w+", row["label"].casefold())) <= vocab, "label absent from transcript")
        check((end <= cta_from and row["job"]!="cta") or
              (start >= cta_from and row["job"]=="cta" and row["mode"]=="presenter"), "CTA reserve")
        if mode != row["mode"]:
            check(bool(row["turn"].strip()), "mode change needs a reason")
        previous, mode = end, row["mode"]
    if previous != length or rows[-1]["job"] != "cta":
        errors.append("Finish on the presenter and call to action")
    return {"pass":not errors, "errors":errors, "ideas":len(rows), "clock":"edited frames"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("timing", type=Path)
    a = parser.parse_args()
    report = lint(read_plan(a.plan), **json.loads(a.timing.read_text(encoding="utf8")))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(not report["pass"]))
