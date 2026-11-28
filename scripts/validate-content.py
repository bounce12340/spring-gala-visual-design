#!/usr/bin/env python3
"""Optional validation of structured design data, not of rendered artwork."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contracts as ct
import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_json(path):
    return ct.load(path)

def validate(data):
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise ValueError("Optional script requires jsonschema. Install it only if desired.") from exc
    schema = load_json(ROOT / "schemas" / "design-request.schema.json")
    Draft202012Validator.check_schema(schema)
    errors = [
        f"{'/'.join(map(str, e.absolute_path))}: {e.message}"
        for e in Draft202012Validator(schema).iter_errors(data)
    ]
    if errors:
        return errors
    def walk(v,path=""):
        if isinstance(v,dict):
            for k,x in v.items():walk(x,path+"."+k)
        elif isinstance(v,list):
            for i,x in enumerate(v):walk(x,path+"."+str(i))
        elif isinstance(v,str) and not v.strip():
            errors.append("Blank field: "+path)
    walk(data)
    content = data["content"]
    import importlib.util
    spec=importlib.util.spec_from_file_location("gala_language",ROOT/"scripts/language-review.py")
    lang=importlib.util.module_from_spec(spec);spec.loader.exec_module(lang)
    try:
        for finding in lang.review(data)["findings"]:
            errors.append("Possible non-Taiwan Traditional Chinese: "+finding["path"])
    except ValueError as exc:errors.append(str(exc))
    ranks=[ct.normalized(a["rank"]) for a in content.get("awards",[])]
    if len(set(ranks))!=len(ranks):errors.append("Duplicate award rank")
    # Detect explicit numeric rank interval conflicts without guessing ambiguous labels.
    import re
    spans=[]
    for rank in ranks:
        match=re.fullmatch(r"(?:第)?([0-9]+)(?:[-–~至]([0-9]+))?(?:名)?",rank)
        if rank=="冠軍":span=(1,1)
        elif rank=="亞軍":span=(2,2)
        elif match:span=(int(match.group(1)),int(match.group(2) or match.group(1)))
        else:continue
        if span[0]<1 or span[1]<span[0] or any(span[0]<=b and a<=span[1] for a,b in spans):
            errors.append("Conflicting explicit rank interval")
        spans.append(span)
    for a in content.get("awards",[]):
        labels=[ct.normalized(x["label"]) for x in a.get("breakdown",[])]
        if len(set(labels))!=len(labels):errors.append("Duplicate breakdown label")
    if data["template"]=="prize-ranking" and len(ranks)<2:errors.append("Ranking requires at least two awards")
    if "items" in content:
        keys=[(ct.normalized(i.get("category","")),ct.normalized(i["label"])) if isinstance(i,dict) else ("",ct.normalized(i)) for i in content["items"]]
        if len(set(keys))!=len(keys):errors.append("Duplicate item in same category")
    import re
    for a in content.get("awards",[]):
        for entry in [a]+a.get("breakdown",[]):
            if "amount_text" in entry:
                m=re.fullmatch(r"(?:NT\$|\$|TWD )?([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?: 元|元)?",entry["amount_text"])
                if not m or int(m.group(1).replace(",",""))!=entry["amount"]:errors.append("Display amount does not match numeric amount")
    if "video_region" in content:
        x,y,w,h=content["video_region"]
        if w<=0 or h<=0:errors.append("Empty video region")
        if not all(k in data["canvas"] for k in ("width","height")):errors.append("Video region requires actual canvas dimensions")
        elif x+w>data["canvas"]["width"] or y+h>data["canvas"]["height"]:errors.append("Video region outside canvas")
    if "advancing_count" in content:
        if "participant_count" not in content:
            errors.append("participant_count required to verify advancing_count")
        elif content["advancing_count"] > content["participant_count"]:
            errors.append("advancing_count exceeds participant_count")
    for index, award in enumerate(content.get("awards", [])):
        if "breakdown" in award and sum(part["amount"] for part in award["breakdown"]) != award["amount"]:
            errors.append(f"awards[{index}]: breakdown sum differs from amount")
    canvas = data["canvas"]
    if ("width" in canvas) != ("height" in canvas):
        errors.append("Canvas width and height must be supplied together")
    elif "width" in canvas:
        a, b = map(int, canvas["aspect_ratio"].split(":"))
        w, h = int(canvas["width"]), int(canvas["height"])
        # Accept at most one pixel of rounding on either axis.
        if abs(Fraction(w) - Fraction(h * a, b)) > 1 and abs(Fraction(h) - Fraction(w * b, a)) > 1:
            errors.append("Canvas dimensions do not match aspect_ratio")
    if "width" in canvas and "height" in canvas:
        if min(canvas["width"],canvas["height"])<64:errors.append("Unusable pixel size")
    if canvas.get("purpose")=="print" or "paper_size" in canvas:
        if not all(k in canvas for k in ("paper_size","orientation","dpi","width","height")):
            errors.append("Print requires paper, orientation, DPI and pixel dimensions")
        else:
            mm={"A3":(420,297),"A4":(297,210)}[canvas["paper_size"]]
            if canvas["orientation"]=="portrait":mm=mm[::-1]
            a,b=map(int,canvas["aspect_ratio"].split(":"))
            if abs(Fraction(a,b)-Fraction(mm[0],mm[1]))>Fraction(1,1000):errors.append("Declared aspect ratio does not match paper")
            if any(abs(canvas[k]-round(m*canvas["dpi"]/25.4))>1 for k,m in zip(("width","height"),mm)):
                errors.append("Print dimensions inconsistent with paper and DPI")
    edit = data.get("edit", {})
    groups = {k: set(edit.get(k, [])) for k in ("locked", "editable", "dependent")}
    for left, right in (("locked", "editable"), ("locked", "dependent"), ("editable", "dependent")):
        overlap = {a+" / "+b for a in groups[left] for b in groups[right] if ct.overlaps(a,b)}
        if overlap:
            errors.append(f"{left}/{right} overlap: {', '.join(sorted(overlap))}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", help="Design request in JSON")
    args = parser.parse_args()
    try:
        errors = validate(load_json(args.request))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps({"status": "fail" if errors else "pass", "errors": errors,
                      "note": "Structured data only; source accuracy and rendered image require separate review."},
                     ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
