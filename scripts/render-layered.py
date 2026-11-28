#!/usr/bin/env python3
"""Optional layered renderer: measured, lossless text in SVG and optional PNG."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contracts as ct
import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont, ImageChops
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "assets/layered"
NS = "http://www.w3.org/2000/svg"
XML = "http://www.w3.org/XML/1998/namespace"
ET.register_namespace("", NS)
PALETTE = {"ink":"#32253F", "navy":"#193F70", "white":"#FFFDF6", "gold":"#FFE2A0"}
# Keep ASCII words and brand names intact. Retain all spaces and punctuation.
TOKEN = re.compile(r"[A-Za-z0-9$%][A-Za-z0-9$%.,!+_:/-]*| +|[^\n]")
NO_START = set("，。、；：！？）》」』】〕〉）］｝…")
NO_END = set("（《「『【〔〈［｛")
MAX_TEXT = 500


def digest(data):
    return hashlib.sha256(data).hexdigest()


class FontFace:
    def __init__(self, path, index=0):
        self.path = Path(path)
        if not self.path.is_file():
            raise ValueError("Font file does not exist")
        self.index = index
        self.sha256 = digest(self.path.read_bytes())
        with TTFont(self.path, fontNumber=index, lazy=True) as font:
            self.cmap = font.getBestCmap() or {}
        self.cache = {}
        self.family, self.style = self.font(40).getname()

    def font(self, size):
        if size not in self.cache:
            self.cache[size] = ImageFont.truetype(str(self.path), size, index=self.index)
        return self.cache[size]

    def check(self, text):
        missing = sorted({c for c in text if c != "\n" and (ord(c) not in self.cmap or self.cmap[ord(c)] == ".notdef")})
        if missing:
            raise ValueError("Font missing glyphs: " + ", ".join(f"U+{ord(c):04X}" for c in missing))


def text_tokens(text):
    result = TOKEN.findall(text)
    result = [part for token in result for part in (re.findall(r"[0-9,]+/?",token) if re.fullmatch(r"[0-9,]+(?:/[0-9,]+)+",token) else [token]) ]
    if "".join(result) != text:
        raise ValueError("Tokenization did not preserve input")
    return result


def wrap_paragraph(text, fits):
    if not text:
        return [""]
    tokens = text_tokens(text)
    result = []
    start = 0
    while start < len(tokens):
        end = start
        while end < len(tokens) and fits("".join(tokens[start:end+1])):
            end += 1
        if end == start:
            return None
        if end < len(tokens):
            while end > start:
                left = "".join(tokens[start:end]).rstrip(" ")
                right = "".join(tokens[end:]).lstrip(" ")
                if left and right and (left[-1] in NO_END or right[0] in NO_START):
                    end -= 1
                else:
                    break
            if end == start:
                return None
        result.append("".join(tokens[start:end]))
        start = end
    return result


def stroke_for(style):
    return 3 if style == "gold" else 0


def fit_text(text, slot, face):
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise ValueError("Text must be nonempty and within safety limit")
    if any(ord(c) < 32 and c != "\n" for c in text):
        raise ValueError("Unsupported control character")
    face.check(text)
    stroke = stroke_for(slot["style"])
    for size in range(slot["max_size"], slot["min_size"] - 1, -1):
        font = face.font(size)
        # Ink bounds and logical advance both matter; preserve trailing spaces.
        def bounds(s):
            b = font.getbbox(s or "M", anchor="ls", stroke_width=stroke)
            left = min(b[0], 0)
            right = max(b[2], font.getlength(s))
            return (left, b[1], right, b[3])
        def fits(s):
            b = bounds(s)
            return b[2] - b[0] <= slot["width"] - 8
        lines = []
        for i, para in enumerate(text.split("\n")):
            part = wrap_paragraph(para, fits)
            if part is None:
                lines = None
                break
            lines.extend({"text":s,"hard_break":bool(i and j == 0)} for j,s in enumerate(part))
        if lines is None or len(lines) > slot["max_lines"]:
            continue
        boxes = [bounds(l["text"]) for l in lines]
        gap = max(5, round(size * .15))
        heights = [b[3] - b[1] for b in boxes]
        total = sum(heights) + gap * (len(lines)-1)
        if total > slot["height"] - 8:
            continue
        y = slot["y"] + (slot["height"] - total)/2
        for line, b, h in zip(lines, boxes, heights):
            width = b[2] - b[0]
            left = slot["x"] + (slot["width"]-width)/2 if slot["align"] == "center" else slot["x"]+4
            line["x"] = round(left-b[0], 2)
            line["y"] = round(y-b[1], 2)
            line["ink_box"] = [round(left,2),round(y,2),round(left+width,2),round(y+h,2)]
            y += h + gap
        reconstructed = "".join(("\n" if l["hard_break"] else "")+l["text"] for l in lines)
        if reconstructed != text:
            raise ValueError("Text changed during layout")
        return {"source":text,"size":size,"style":slot["style"],"lines":lines}
    raise ValueError("Cannot fit full text at allowed font sizes/line count; revise layout, not content")


def load_layouts():
    return ct.load(ART/"layouts.json")


def make_layout(request, face):
    if not isinstance(request, dict) or set(request) != {"template","fields"}:
        raise ValueError("Request must contain exactly template and fields")
    config = load_layouts()
    if request["template"] not in config["templates"]:
        raise ValueError("Unsupported layered template")
    spec = config["templates"][request["template"]]
    values = request["fields"]
    if not isinstance(values, dict) or set(values) != set(spec["slots"]):
        raise ValueError("Missing or extra fields; do not change the content contract")
    source = ART/spec["art"]
    fields = {}
    for k, slot in spec["slots"].items():
        if k=="amount" and not ct.amount_string(values[k]):raise ValueError("Invalid monetary display")
        try:
            fields[k] = fit_text(values[k],slot,face)
        except ValueError as exc:
            raise ValueError(f"{k}: {exc}") from exc
    return {"template":request["template"],"version":config["version"],"canvas":config["canvas"],
            "art_sha256":digest(source.read_bytes()),"layout_sha256":digest((ART/"layouts.json").read_bytes()),
            "font":{"family":face.family,"style":face.style,"sha256":face.sha256,"index":face.index},
            "fields":fields,"visual_review":"not_verified"}


def verify_report(request, report, face=None):
    try:
        config=load_layouts()
        spec=config["templates"][request["template"]]
        if report["template"]!=request["template"] or report["version"]!=ct.VERSION:
            return False
        if report["canvas"]!=config["canvas"] or report["art_sha256"]!=ct.sha((ART/spec["art"]).read_bytes()) or report["layout_sha256"]!=ct.sha((ART/"layouts.json").read_bytes()):
            return False
        if not ct.valid_hash(report["font"]["sha256"]) or set(report["fields"])!=set(spec["slots"]) or set(request["fields"])!=set(spec["slots"]):
            return False
        for key,f in report["fields"].items():
            slot=spec["slots"][key]
            if f["source"]!=request["fields"][key] or f["style"]!=slot["style"] or not slot["min_size"]<=f["size"]<=slot["max_size"] or not 1<=len(f["lines"])<=slot["max_lines"]:
                return False
            if "".join(("\n" if l["hard_break"] else "")+l["text"] for l in f["lines"])!=f["source"]:
                return False
            for line in f["lines"]:
                x,y=line["x"],line["y"]
                x0,y0,x1,y1=line["ink_box"]
                if not (slot["x"]<=x0<=x1<=slot["x"]+slot["width"] and slot["y"]<=y0<=y1<=slot["y"]+slot["height"] and slot["x"]-f["size"]<=x<=slot["x"]+slot["width"] and slot["y"]-f["size"]<=y<=slot["y"]+slot["height"]+f["size"]):
                    return False
        # A real font allows exact remeasurement; metadata-only validation cannot prove pixel fidelity.
        if face is not None:
            expected=make_layout(request,face)
            if any(report[k]!=expected[k] for k in expected):return False
        return True
    except (KeyError,TypeError,ValueError,IndexError):
        return False

def report_request(report):
    return {"template":report["template"],"fields":{k:v["source"] for k,v in report["fields"].items()}}

def require_report(report,face=None):
    if not verify_report(report_request(report),report,face):
        raise ValueError("Stale or inconsistent layout evidence")


def svg_tree(report,face=None):
    if face is None:raise ValueError("Actual measured font required for SVG rendering")
    require_report(report,face)
    spec = load_layouts()["templates"][report["template"]]
    tree = ET.parse(ART/spec["art"])
    root = tree.getroot()
    title = root.find(f"{{{NS}}}title")
    if title is not None:
        title.text = report["fields"]["title"]["source"]
    defs=root.find(f"{{{NS}}}defs")
    grad=ET.SubElement(defs,f"{{{NS}}}linearGradient",{"id":"text-gold","x1":"0%","y1":"0%","x2":"0%","y2":"100%"})
    for offset,color in [("0%","#FFF8C4"),("50%","#FAD566"),("100%","#D39735")]:
        ET.SubElement(grad,f"{{{NS}}}stop",{"offset":offset,"stop-color":color})
    group = ET.SubElement(root,f"{{{NS}}}g",{"id":"editable-text","font-family":report["font"]["family"],
                      "font-weight":"bold" if "bold" in report["font"]["style"].lower() else "normal"})
    for key, field in report["fields"].items():
        attrs = {"id":"field-"+key,"data-field":key,"font-size":str(field["size"]),
                 "fill":PALETTE[field["style"]],f"{{{XML}}}space":"preserve"}
        if field["style"] == "gold":
            attrs.update({"fill":"url(#text-gold)","stroke":"#80521E","stroke-width":"2","paint-order":"stroke fill"})
        node = ET.SubElement(group,f"{{{NS}}}text",attrs)
        for line in field["lines"]:
            span = ET.SubElement(node,f"{{{NS}}}tspan",{"x":str(line["x"]),"y":str(line["y"]),
                                "data-hard-break":"1" if line["hard_break"] else "0"})
            span.text = line["text"]
    return tree


def svg_fields(tree):
    out={}
    for node in tree.iter():
        key=node.get("data-field")
        if key:
            if key in out or node.tag!=f"{{{NS}}}text":
                raise ValueError("Duplicate or invalid SVG field: "+key)
            out[key]="".join(("\n" if span.get("data-hard-break")=="1" else "")+(span.text or "") for span in node)
    return out


def png_bytes(report, face):
    require_report(report,face)
    spec = load_layouts()["templates"][report["template"]]
    try:
        import cairosvg
    except ImportError as exc:
        raise ValueError("PNG requires CairoSVG; SVG-only output remains available") from exc
    art = cairosvg.svg2png(bytestring=(ART/spec["art"]).read_bytes(),unsafe=False)
    im = Image.open(io.BytesIO(art)).convert("RGBA")
    if im.size != (report["canvas"]["width"], report["canvas"]["height"]):
        raise ValueError("Raster artwork dimensions do not match layout")
    draw = ImageDraw.Draw(im)
    for f in report["fields"].values():
        font = face.font(f["size"])
        for line in f["lines"]:
            x,y = line["x"],line["y"]
            if f["style"] == "gold":
                # Metallic fill and a restrained outline, confined to the measured box.
                draw.text((x,y),line["text"],font=font,anchor="ls",fill="#80521E",
                          stroke_width=2,stroke_fill="#80521E")
                mask=Image.new("L",im.size,0)
                ImageDraw.Draw(mask).text((x,y),line["text"],font=font,anchor="ls",fill=255)
                bounds=mask.getbbox()
                if bounds:
                    a,b,c,d=bounds
                    gradient=Image.new("RGBA",(c-a,d-b))
                    gdraw=ImageDraw.Draw(gradient)
                    stops=((255,248,196),(250,213,102),(211,151,53))
                    for row in range(d-b):
                        z=row/max(1,d-b-1)*2
                        j=min(1,int(z)); t=z-j
                        rgb=tuple(round((1-t)*stops[j][i]+t*stops[j+1][i]) for i in range(3))
                        gdraw.line((0,row,c-a,row),fill=rgb+(255,))
                    im.paste(gradient,(a,b),mask.crop(bounds))
            else:
                draw.text((x,y),line["text"],font=font,anchor="ls",fill=PALETTE[f["style"]])
    buf=io.BytesIO()
    im.save(buf,format="PNG")
    return buf.getvalue()


def compare_revision(before, after, allowed, before_png=None, after_png=None, *, expected=None, face=None):
    """Check frozen artwork/layout/font/fields and optional outside-slot pixels."""
    slots=load_layouts()["templates"][before["template"]]["slots"]
    if not allowed or not set(allowed)<=set(slots):
        raise ValueError("Explicit known editable fields required")
    differences=[]
    if expected is None or face is None:
        return {"status":"not_verified","differences":[],"outside_box_pixels":"not_verified","visual_review":"not_verified","reason":"Expected request and actual font required"}
    if not verify_report(expected,after,face) or not verify_report(report_request(before),before,face):
        return {"status":"fail","differences":["content_or_evidence_mismatch"],"outside_box_pixels":"not_verified","visual_review":"not_verified"}
    changed={k for k in slots if before["fields"][k]["source"]!=after["fields"][k]["source"]}
    if changed!=set(allowed):differences.append("changed_fields_mismatch")
    for k in ("template","version","canvas","art_sha256","layout_sha256","font"):
        if before[k]!=after[k]:
            differences.append(k)
    for k in slots:
        if k not in allowed and before["fields"].get(k)!=after["fields"].get(k):
            differences.append("locked:"+k)
    if (before_png is None)!=(after_png is None):
        raise ValueError("Both PNGs are required for pixel comparison")
    pixel_status="not_verified"
    if before_png is not None:
        if before_png!=png_bytes(before,face) or after_png!=png_bytes(after,face):
            return {"status":"fail","differences":["artifact_mismatch"],"outside_box_pixels":"not_verified","visual_review":"not_verified"}
        a=Image.open(io.BytesIO(before_png)).convert("RGBA")
        b=Image.open(io.BytesIO(after_png)).convert("RGBA")
        if a.size!=b.size or a.size!=(before["canvas"]["width"],before["canvas"]["height"]):
            differences.append("pixel_dimensions")
            pixel_status="fail"
        else:
            diff=ImageChops.difference(a,b)
            mask=Image.new("L",a.size,255)
            draw=ImageDraw.Draw(mask)
            for key in allowed:
                s=slots[key]
                draw.rectangle((s["x"],s["y"],s["x"]+s["width"]-1,s["y"]+s["height"]-1),fill=0)
            nonzero=any(ImageChops.multiply(channel,mask).getbbox() for channel in diff.split())
            pixel_status="fail" if nonzero else "pass"
            if nonzero:
                differences.append("outside_edit_boxes")
    return {"status":"fail" if differences else ("pass" if pixel_status=="pass" else "not_verified"), "differences":differences,
            "outside_box_pixels":pixel_status,"visual_review":"not_verified"}


def write_new(path,data):
    with Path(path).open("xb") as out:
        out.write(data)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request")
    parser.add_argument("output", help="New editable SVG path")
    parser.add_argument("--font",required=True,help="Local, licensed font file")
    parser.add_argument("--font-index",type=int,default=0)
    parser.add_argument("--png",help="Optional new PNG path")
    parser.add_argument("--report",help="Optional new layout evidence JSON path")
    args=parser.parse_args()
    try:
        req=ct.load(args.request)
        paths=[Path(p).resolve() for p in [args.output,args.png,args.report] if p]
        if len(set(paths)) != len(paths) or any(p.exists() for p in paths):
            raise ValueError("Output paths must be distinct and not already exist")
        if Path(args.output).suffix.lower() != ".svg" or (args.png and Path(args.png).suffix.lower() != ".png") or (args.report and Path(args.report).suffix.lower() != ".json"):
            raise ValueError("Output extensions must match requested file formats")
        face=FontFace(args.font,args.font_index)
        report=make_layout(req,face)
        tree=svg_tree(report,face)
        svg=ET.tostring(tree.getroot(),encoding="utf-8",xml_declaration=True)
        if not verify_report(req,report,face) or svg_fields(ET.ElementTree(ET.fromstring(svg))) != req["fields"]:
            raise ValueError("Rendered content does not match source")
        png=png_bytes(report,face) if args.png else None
        outputs={args.output:svg}
        if args.png:outputs[args.png]=png
        if args.report:
            report["artifacts"]={Path(p).name:ct.sha(data) for p,data in outputs.items()}
            outputs[args.report]=json.dumps(report,ensure_ascii=False,indent=2).encode("utf-8")
        ct.publish(outputs)
        print(json.dumps({"status":"rendered","text_fields":"pass","visual_review":"not_verified","font_family":face.family},ensure_ascii=False))
        return 0
    except (ValueError,OSError,TypeError,KeyError,ET.ParseError) as exc:
        print(str(exc),file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
