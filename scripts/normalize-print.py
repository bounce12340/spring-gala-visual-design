"""Optional letterbox-only PNG print layout; never crop/stretch or invent native detail."""
import argparse,io,json,sys
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contracts as ct

def normalize(source,paper,orientation,dpi,*,allow_upsample=False):
    if paper not in {"A3","A4"} or orientation not in {"landscape","portrait"} or type(dpi) is not int or not 72<=dpi<=1200:
        raise ValueError("Invalid print specification")
    mm={"A3":(420,297),"A4":(297,210)}[paper]
    if orientation=="portrait":mm=mm[::-1]
    target=tuple(round(x*dpi/25.4) for x in mm)
    if target[0]*target[1]>45000000:raise ValueError("Print canvas too large")
    with Image.open(io.BytesIO(source)) as src:
        if src.format not in {"PNG","JPEG"} or getattr(src,"n_frames",1)!=1:raise ValueError("Single PNG/JPEG required")
        src.load()
        scale=min(target[0]/src.width,target[1]/src.height)
        if scale>1 and not allow_upsample:raise ValueError("Source detail insufficient at requested DPI; explicit upsampling permission required")
        size=tuple(max(1,round(x*scale)) for x in src.size)
        im=Image.new("RGBA",target,"#FBF6EA")
        part=src.convert("RGBA").resize(size,Image.Resampling.LANCZOS)
        xy=((target[0]-size[0])//2,(target[1]-size[1])//2)
        im.alpha_composite(part,xy)
        opts={"dpi":(dpi,dpi)}
        # ICC may describe a different mode; do not falsely certify a converted color profile.
        out=io.BytesIO();im.convert("RGB").save(out,format="PNG",**opts)
        data=out.getvalue()
        return data,{"source_sha256":ct.sha(source),"artifact_sha256":ct.sha(data),"paper":paper,"orientation":orientation,
                     "size":list(target),"dpi":dpi,"effective_source_dpi":round(dpi/scale,2),"upsampled":scale>1,
                     "padding":True,"visual_review":"not_verified","print_color_review":"not_verified"}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source");p.add_argument("output");p.add_argument("--paper",choices=["A3","A4"],required=True);p.add_argument("--orientation",choices=["landscape","portrait"],required=True);p.add_argument("--dpi",type=int,default=300);p.add_argument("--allow-upsample",action="store_true");p.add_argument("--report",required=True);a=p.parse_args()
    try:
        data,e=normalize(Path(a.source).read_bytes(),a.paper,a.orientation,a.dpi,allow_upsample=a.allow_upsample)
        ct.publish({a.output:data,a.report:ct.canonical(e)});return 0
    except (OSError,ValueError,TypeError) as exc:print(str(exc),file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
