#!/usr/bin/env python3
"""Optional layered renderer: measured, lossless text in SVG and optional PNG."""
import argparse
import hashlib
import io
import json
import re
import sys
import shutil
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont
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
    return json.loads((ART/"layouts.json").read_text(encoding="utf-8"))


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
        try:
            fields[k] = fit_text(values[k],slot,face)
        except ValueError as exc:
            raise ValueError(f"{k}: {exc}") from exc
    return {"template":request["template"],"version":config["version"],"canvas":config["canvas"],
            "art_sha256":digest(source.read_bytes()),"layout_sha256":digest((ART/"layouts.json").read_bytes()),
            "font":{"family":face.family,"style":face.style,"sha256":face.sha256,"index":face.index},
            "fields":fields,"visual_review":"not_verified"}


def verify_report(request, report):
    return request["template"] == report["template"] and request["fields"] == {
        key:"".join(("\n" if line["hard_break"] else "")+line["text"] for line in f["lines"])
        for key,f in report["fields"].items()}


def svg_tree(report):
    spec = load_layouts()["templates"][report["template"]]
    tree = ET.parse(ART/spec["art"])
    root = tree.getroot()
    title = root.find(f"{{{NS}}}title")
    if title is not None:
        title.text = report["fields"]["title"]["source"]
    group = ET.SubElement(root,f"{{{NS}}}g",{"id":"editable-text","font-family":report["font"]["family"],
                      "font-weight":"bold" if "bold" in report["font"]["style"].lower() else "normal"})
    for key, field in report["fields"].items():
        attrs = {"id":"field-"+key,"data-field":key,"font-size":str(field["size"]),
                 "fill":PALETTE[field["style"]],f"{{{XML}}}space":"preserve"}
        if field["style"] == "gold":
            attrs.update({"stroke":"#80521E","stroke-width":"2","paint-order":"stroke fill"})
        node = ET.SubElement(group,f"{{{NS}}}text",attrs)
        for line in field["lines"]:
            span = ET.SubElement(node,f"{{{NS}}}tspan",{"x":str(line["x"]),"y":str(line["y"]),
                                "data-hard-break":"1" if line["hard_break"] else "0"})
            span.text = line["text"]
    return tree


def svg_fields(tree):
    return {node.get("data-field"):"".join(("\n" if span.get("data-hard-break") == "1" else "")+(span.text or "")
             for span in node) for node in tree.iter() if node.get("data-field")}


def png_bytes(report, face):
    spec = load_layouts()["templates"][report["template"]]
    source = (ART/spec["art"]).read_bytes()
    try:
        import cairosvg
    except ImportError:
        # Only fixed, built-in artwork is passed to the local rasterizer.
        binary = shutil.which("magick")
        if not binary:
            raise ValueError("PNG output requires CairoSVG or local ImageMagick")
        proc = subprocess.run([binary,"svg:-","png:-"], input=source,
                              capture_output=True, timeout=30, check=False)
        if proc.returncode:
            raise ValueError("Local SVG rasterizer failed: "+proc.stderr.decode(errors="replace")[:400])
        art = proc.stdout
    else:
        art = cairosvg.svg2png(bytestring=source,unsafe=False)
    im = Image.open(io.BytesIO(art)).convert("RGBA")
    if im.size != (report["canvas"]["width"], report["canvas"]["height"]):
        raise ValueError("Raster artwork dimensions do not match layout")
    draw = ImageDraw.Draw(im)
    for f in report["fields"].values():
        font = face.font(f["size"])
        for line in f["lines"]:
            x,y = line["x"],line["y"]
            if f["style"] == "gold":
                draw.text((x,y),line["text"],font=font,anchor="ls",fill="#F7D575",
                          stroke_width=2,stroke_fill="#80521E")
            else:
                draw.text((x,y),line["text"],font=font,anchor="ls",fill=PALETTE[f["style"]])
    buf=io.BytesIO()
    im.save(buf,format="PNG")
    return buf.getvalue()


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
        req=json.loads(Path(args.request).read_text(encoding="utf-8"))
        paths=[Path(p).resolve() for p in [args.output,args.png,args.report] if p]
        if len(set(paths)) != len(paths) or any(p.exists() for p in paths):
            raise ValueError("Output paths must be distinct and not already exist")
        if Path(args.output).suffix.lower() != ".svg" or (args.png and Path(args.png).suffix.lower() != ".png") or (args.report and Path(args.report).suffix.lower() != ".json"):
            raise ValueError("Output extensions must match requested file formats")
        face=FontFace(args.font,args.font_index)
        report=make_layout(req,face)
        tree=svg_tree(report)
        svg=ET.tostring(tree.getroot(),encoding="utf-8",xml_declaration=True)
        if not verify_report(req,report) or svg_fields(ET.ElementTree(ET.fromstring(svg))) != req["fields"]:
            raise ValueError("Rendered content does not match source")
        png=png_bytes(report,face) if args.png else None
        write_new(args.output,svg)
        if args.png:
            write_new(args.png,png)
        if args.report:
            write_new(args.report,json.dumps(report,ensure_ascii=False,indent=2).encode("utf-8"))
        print(json.dumps({"status":"rendered","text_fields":"pass","visual_review":"not_verified","font_family":face.family},ensure_ascii=False))
        return 0
    except (ValueError,OSError,TypeError,KeyError,ET.ParseError) as exc:
        print(str(exc),file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
