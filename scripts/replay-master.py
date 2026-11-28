#!/usr/bin/env python3
"""Optional private raster-master reuse/patch. No network or automatic approval."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contracts as ct
import argparse
import hashlib
import io
import json
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw

VERSION = ct.VERSION


def sha(data):
    return hashlib.sha256(data).hexdigest()


def local_bytes(root, relative, expected):
    if not isinstance(relative, str) or Path(relative).is_absolute():
        raise ValueError("Use a relative private workspace path")
    root = root.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Missing or unsafe private asset")
    data = path.read_bytes()
    if sha(data) != expected:
        raise ValueError("Asset hash mismatch")
    return data


def png_image(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.format != "PNG" or getattr(im, "n_frames", 1) != 1:
            raise ValueError("A single-frame PNG master/patch is required")
        return im.convert("RGBA")


def valid_fields(fields):
    return isinstance(fields, dict) and bool(fields) and all(
        isinstance(k,str) and k and isinstance(v,str) and v.strip()
        for k,v in fields.items())


def validate_box(box, size):
    if not isinstance(box, list) or len(box)!=4 or any(type(v) is not int for v in box):
        raise ValueError("Invalid patch box")
    x,y,w,h = box
    if x<0 or y<0 or w<=0 or h<=0 or x+w>size[0] or y+h>size[1]:
        raise ValueError("Patch box outside image")
    return (x,y,x+w,y+h)


def outside_equal(before, after, boxes):
    if before.size != after.size:
        return False
    mask = Image.new("L", before.size, 255)
    draw = ImageDraw.Draw(mask)
    for x0,y0,x1,y1 in boxes:
        draw.rectangle((x0,y0,x1-1,y1-1), fill=0)
    diff = ImageChops.difference(before.convert("RGBA"), after.convert("RGBA"))
    return not any(ImageChops.multiply(c,mask).getbbox() for c in diff.split())


def execute(root, master, request, *, trusted_manifest_sha256=None):
    if master.get("status") not in {"candidate","approved"}:
        raise ValueError("Rejected or unknown master status")
    if master["status"]=="approved" and (not ct.nonblank(master.get("approval_evidence")) or trusted_manifest_sha256!=ct.sha(ct.canonical(master))):
        raise ValueError("Approved master requires explicit user approval evidence")
    if master.get("status")=="candidate" and request.get("allow_candidate") is not True:
        raise ValueError("Candidate requires explicit preview permission")
    if set(request)-{"template","revision","fields","allow_candidate","patches"}:
        raise ValueError("Unknown request keys")
    if request.get("template")!=master.get("template") or request.get("revision")!=master.get("revision"):
        raise ValueError("Master identity/revision mismatch")
    old,new=master.get("fields"),request.get("fields")
    if not valid_fields(old) or not valid_fields(new) or set(old)!=set(new):
        raise ValueError("Complete matching content contract is required")
    source=local_bytes(root, master["source"],master["sha256"])
    original=png_image(source)
    if list(original.size)!=master.get("size"):
        raise ValueError("Source dimensions mismatch")
    changes={key for key in old if old[key]!=new[key]}
    patches=request.get("patches",{})
    if not isinstance(patches,dict) or set(patches)!=changes:
        raise ValueError("Patch fields must equal exactly changed fields")
    report={"version":VERSION,"template":master["template"],"revision":master["revision"],
            "source_sha256":master["sha256"],"size":list(original.size),
            "changed_fields":sorted(changes),"master_status":master["status"],
            "visual_review":"not_verified","content_review":"not_verified",
            "user_approval":"pending"}
    if not changes:
        report.update(mode="exact_reuse",byte_identity=True,outside_box_pixels="pass",
                      output_sha256=sha(source))
        return source,report
    regions=master.get("editable",{})
    if not changes<=set(regions):
        raise ValueError("Changed field lacks a reviewed editable region")
    all_boxes={k:validate_box(v,original.size) for k,v in regions.items()}
    if not set(all_boxes)<=set(old):raise ValueError("Unknown editable field")
    for field in changes:
        box=all_boxes[field]
        if box==(0,0,*original.size):raise ValueError("Full-canvas patch is not a local edit")
        if any(ct.rect_overlap(box,b) for k,b in all_boxes.items() if k!=field):
            raise ValueError("Patch intersects another registered field")
    # All locked field regions must be registered for a trusted approved patch.
    if master["status"]=="approved" and set(all_boxes)!=set(old):
        raise ValueError("Approved patch requires geometry for all fields")
    if sum((all_boxes[k][2]-all_boxes[k][0])*(all_boxes[k][3]-all_boxes[k][1]) for k in changes)>=original.width*original.height:
        raise ValueError("Patch union covers whole canvas")
    output=original.copy()
    boxes=[]
    for field in sorted(changes):
        item=patches[field]
        if item.get("source_sha256")!=master["sha256"] or item.get("old")!=old[field] or item.get("new")!=new[field]:
            raise ValueError("Patch source or content contract mismatch")
        box=validate_box(regions[field],original.size)
        if any(box[0]<b[2] and b[0]<box[2] and box[1]<b[3] and b[1]<box[3] for b in boxes):
            raise ValueError("Overlapping changed regions require a different master")
        patch=png_image(local_bytes(root,item["path"],item["sha256"]))
        if patch.size!=(box[2]-box[0],box[3]-box[1]):
            raise ValueError("Patch dimensions mismatch")
        output.paste(patch,box[:2])
        boxes.append(box)
    if not outside_equal(original,output,boxes):
        raise ValueError("Unexpected changes outside editable regions")
    if ImageChops.difference(original,output).convert("RGB").getbbox() is None:
        if not any(c.getbbox() for c in ImageChops.difference(original,output).split()):
            raise ValueError("Changed content produced unchanged pixels")
    # Check each declared changed field has actual pixel change.
    for box in boxes:
        if not any(c.getbbox() for c in ImageChops.difference(original.crop(box),output.crop(box)).split()):
            raise ValueError("A declared changed field produced no pixel change")
    buf=io.BytesIO()
    with Image.open(io.BytesIO(source)) as src:
        from PIL import PngImagePlugin
        meta=PngImagePlugin.PngInfo()
        for k,v in src.text.items():meta.add_text(k,v)
        options={k:src.info[k] for k in ("dpi","icc_profile","exif") if k in src.info}
        output.save(buf,format="PNG",pnginfo=meta,**options)
    data=buf.getvalue()
    report.update(mode="bounded_patch",byte_identity=False,outside_box_pixels="pass",
                  output_sha256=sha(data),boxes=[list(b) for b in boxes])
    return data,report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",help="Private master manifest JSON")
    parser.add_argument("request",help="Local request JSON")
    parser.add_argument("output",help="New PNG path")
    parser.add_argument("--report",required=True,help="New JSON evidence path")
    parser.add_argument("--trusted-manifest-sha256",help="Digest obtained from independently trusted manifest registry")
    args=parser.parse_args()
    try:
        manifest=Path(args.manifest)
        master=ct.load(manifest)
        request=ct.load(args.request)
        output,report=Path(args.output),Path(args.report)
        if output.suffix.lower()!=".png" or report.suffix.lower()!=".json" or output.resolve()==report.resolve() or output.exists() or report.exists():
            raise ValueError("Use distinct new output PNG and report JSON")
        data,evidence=execute(manifest.parent,master,request,trusted_manifest_sha256=args.trusted_manifest_sha256)
        ct.publish({output:data,report:json.dumps(evidence,ensure_ascii=False,indent=2).encode("utf-8")})
        print(json.dumps(evidence,ensure_ascii=False))
        return 0
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print(str(exc),file=sys.stderr);return 2


if __name__=="__main__":
    sys.exit(main())
