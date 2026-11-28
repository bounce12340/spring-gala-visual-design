"""Optional contract-driven adaptive candidate renderer, PNG only.
Original stylized vector illustrations, not native AI generation. Review required.
"""
import argparse
import importlib.util
import io
import json
import math
import sys
from pathlib import Path
from PIL import Image, ImageDraw, PngImagePlugin
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contracts as ct
ROOT=Path(__file__).resolve().parent.parent
def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/"scripts"/(name+".py"))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
L=module("render-layered")
G=module("task-gate")

def render(task,face):
    if task.get("reference") is not None:raise ValueError("Reference-based rendering requires a reviewed reference-aware artwork layer")
    G.validate_task(task)
    req=task["request"];c=req["content"];can=req["canvas"];kind=req["template"]
    if req.get("edit"):raise ValueError("Adaptive renderer creates new candidates; use bounded edit for existing images")
    if req.get("style"):raise ValueError("Custom style requires a reviewed artwork layer")
    if req["constraints"]["output_count"]!=1:raise ValueError("Render one explicitly isolated task per output")
    if "width" in can:w,h=int(can["width"]),int(can["height"])
    else:
        a,b=map(int,can["aspect_ratio"].split(":"));w,h=1600,round(1600*b/a)
    if max(w,h)>10000 or w*h>45000000:raise ValueError("Canvas exceeds bounded renderer size")
    s=min(w/1600,h/900)
    def u(x):return round(x*s)
    im=Image.new("RGB",(w,h),can.get("background","#FBF6EA"))
    d=ImageDraw.Draw(im)
    dark="#193F70";purple="#542078";wine="#801C35";gold="#D4AF65";ink="#32253F"
    fields={};regions=[]
    def card(box,fill="#FFFDF8",outline=gold,r=22):
        d.rounded_rectangle(box,radius=max(1,u(r)),fill=fill,outline=outline,width=max(1,u(3)))
    def label(key,value,box,high=64,low=24,lines=2,align="center",color=ink):
        x,y,x1,y1=map(int,box)
        if x<0 or y<0 or x1>w or y1>h or x1<=x or y1<=y:raise ValueError("Invalid content box: "+key)
        if any(ct.rect_overlap((x,y,x1,y1),b) for b in regions):raise ValueError("Colliding content box: "+key)
        regions.append((x,y,x1,y1))
        slot={"x":x,"y":y,"width":x1-x,"height":y1-y,"max_size":max(10,u(high)),"min_size":max(8,u(low)),"max_lines":lines,"align":align,"style":"ink"}
        f=L.fit_text(value,slot,face)
        for l in f["lines"]:d.text((l["x"],l["y"]),l["text"],font=face.font(f["size"]),anchor="ls",fill=color)
        fields[key]={"source":value,"box":[x,y,x1,y1],"size":f["size"],"lines":f["lines"]}
    m=max(16,u(55));top=max(u(125),round(h*.13));bottom=h-m
    label("title",c["title"],(m,m,w-m,top),86,38,1,color=dark)
    if "stage" in c:
        label("stage",c["stage"],(m,top+u(4),w-m,top+u(56)),40,25,1,color=purple)
        top+=u(66)
    area=(m,top+u(20),w-m,bottom)
    x,y,x1,y1=area
    if "notice" in c:
        label("notice",c["notice"],(m,bottom-u(75),w-m,bottom),44,26,2,color=dark)
        y1=bottom-u(93)
    if kind in {"prize-announcement","prize-ranking"}:
        awards=c["awards"];gap=u(18);rh=(y1-y-gap*(len(awards)-1))//len(awards)
        if rh<u(100):raise ValueError("Too many awards for readable layout")
        for i,a in enumerate(awards):
            yy=y+i*(rh+gap);box=(x,yy,x1,yy+rh);card(box,purple)
            label("rank"+str(i),a["rank"],(x+u(20),yy+u(12),x+round((x1-x)*.30),yy+rh-u(12)),54,29,2,color="#FFFFFF")
            val=a.get("amount_text",f'{a["amount"]:,}'+(" 元" if c.get("currency")=="TWD" else (" "+c["currency"] if c.get("currency") else "")))
            bx=x+round((x1-x)*.32)
            mid=yy+rh-(u(58) if a.get("breakdown") else u(12))
            label("amount"+str(i),val,(bx,yy+u(12),x1-u(20),mid),118,38,1,color="#FFE2A0")
            if a.get("breakdown"):
                text=" ＋ ".join(p["label"]+" "+p.get("amount_text",f'{p["amount"]:,}') for p in a["breakdown"])
                label("breakdown"+str(i),text,(bx,mid+u(4),x1-u(20),yy+rh-u(8)),36,23,2,color="#FFFFFF")
    elif kind=="event-flow":
        steps=c["steps"];gap=u(9);cw=(x1-x-gap*(len(steps)-1))//len(steps)
        if cw<u(100):raise ValueError("Too many steps for single row; request a larger canvas or split")
        for i,st in enumerate(steps):
            xx=x+i*(cw+gap);box=(xx,y+u(40),xx+cw,y1-u(50));col=wine if i%2==0 else dark
            card(box,col,r=14)
            mid=(box[1]+box[3])//2
            label("step"+str(i),st["label"],(xx+u(4),box[1]+u(20),xx+cw-u(4),mid),46,24,3,color="#FFFFFF")
            detail=st["detail"] # wrapping may split on explicit slash between amounts only
            if "/" in detail and all(p.strip().replace(",","").isdigit() for p in detail.split("/")):
                # Retain slash, insert visual wrap only via tokenization in fit_text.
                detail=detail
            label("detail"+str(i),detail,(xx+u(4),mid+u(4),xx+cw-u(4),box[3]-u(12)),38,18,5,color="#FFE2A0")
    elif kind=="queue-guidance":
        items=[i if isinstance(i,dict) else {"label":i} for i in c["items"]]
        ah=max(u(80),round((y1-y)*.22));cy=y+ah//2
        left=c["direction"]=="left-to-right";ax=x+u(80);az=x1-u(80)
        if left:pts=[(ax,cy-u(25)),(az-u(75),cy-u(25)),(az-u(75),cy-u(53)),(az,cy),(az-u(75),cy+u(53)),(az-u(75),cy+u(25)),(ax,cy+u(25))]
        else:pts=[(x+x1-a,b) for a,b in [(ax,cy-u(25)),(az-u(75),cy-u(25)),(az-u(75),cy-u(53)),(az,cy),(az-u(75),cy+u(53)),(az-u(75),cy+u(25)),(ax,cy+u(25))]]
        d.polygon(pts,fill=wine,outline="#FFFFFF",width=max(1,u(3)))
        y+=ah+u(16);cols=min(4,len(items));rows=math.ceil(len(items)/cols);gap=u(14)
        cw=(x1-x-gap*(cols-1))//cols;rh=(y1-y-gap*(rows-1))//rows
        if rh<u(100):raise ValueError("Too many items for readable grid")
        for i,item in enumerate(items):
            xx=x+(i%cols)*(cw+gap);yy=y+(i//cols)*(rh+gap)
            card((xx,yy,xx+cw,yy+rh))
            shape=item.get("shape","none");cx=xx+cw//2
            # Only explicitly typed foods are drawn; no inferred flavor ingredients.
            if shape!="none":
                iw=min(cw-u(30),u(155));ih=min(rh//3,u(74));px=cx-iw//2;py=yy+u(12)
                if shape=="eclair":
                    d.rounded_rectangle((px,py,px+iw,py+ih),radius=ih//2,fill="#C88439",outline="#754620",width=max(1,u(3)))
                    d.rounded_rectangle((px+u(8),py+u(5),px+iw-u(8),py+ih//2),radius=max(1,ih//5),fill="#754620")
                else:
                    dd=min(iw,ih);d.ellipse((cx-dd//2,py,cx+dd//2,py+dd),fill="#DCA45D" if shape!="ice-cream" else "#B3CA95",outline="#9C6E3F",width=max(1,u(2)))
                ty=yy+rh//2
            else:ty=yy+u(10)
            val=item["label"]
            if item.get("category"):val=item["category"]+"\n"+val
            label("item"+str(i),val,(xx+u(8),ty,xx+cw-u(8),yy+rh-u(8)),46,23,3,color=dark)
    elif kind in {"game-rules","game-video","general-notice","event-cover"}:
        if "rules" in c and "required_text" in c:raise ValueError("Ambiguous rule content: provide one explicit list")
        rules=c.get("rules",c.get("required_text",[]))
        if "participant_count" in c:
            summary=f'共{c["participant_count"]}桌'
            if "advancing_count" in c:summary+=f' 取{c["advancing_count"]}桌'
            label("participants",summary,(x,y,x1,y+u(55)),43,26,1,color=purple);y+=u(66)
        if kind=="game-video":
            vx,vy,vw,vh=c["video_region"];vb=(vx,vy,vx+vw,vy+vh)
            if vx<x or vy<y or vx+vw>x1 or vy+vh>y1:raise ValueError("Video region outside available content area")
            if any(ct.rect_overlap(vb,b) for b in regions):raise ValueError("Video region overlaps text")
            card(vb,fill="#FFFFFF");regions.append(vb)
            x=vx+vw+u(20)
        if rules:
            gap=u(14);rh=(y1-y-gap*(len(rules)-1))//len(rules)
            if rh<u(65) or x1-x<u(220):raise ValueError("Rules do not fit")
            for i,r in enumerate(rules):
                yy=y+i*(rh+gap);card((x,yy,x1,yy+rh))
                label("rule"+str(i),r,(x+u(16),yy+u(8),x1-u(16),yy+rh-u(8)),56,26,4,align="left")
    else:raise ValueError("Unsupported task")
    # Explicitly reject unrendered semantic fields rather than silently omit content.
    allowed={"title","stage","notice"}
    allowed.update({"awards","currency","award_basis"} if kind.startswith("prize-") else {"steps","direction"} if kind=="event-flow" else {"items","direction"} if kind=="queue-guidance" else {"rules","required_text","participant_count","advancing_count","video_region"})
    if set(c)-allowed:raise ValueError("Unsupported content fields: "+str(sorted(set(c)-allowed)))
    if "video_region" in c and kind!="game-video":raise ValueError("Video region requires game-video template")
    if c.get("award_basis"):raise ValueError("Explicit award basis needs a visible field; use notice or separate layout")
    if any("icon" in a for a in c.get("awards",[])):raise ValueError("Custom award icons require a reviewed artwork layer")
    options={}
    if "dpi" in can:options["dpi"]=(can["dpi"],can["dpi"])
    out=io.BytesIO();im.save(out,format="PNG",**options)
    raw=out.getvalue()
    return raw,{"task_sha256":task["task_sha256"],"skill_version":ct.VERSION,"artifact_sha256":ct.sha(raw),"fields":fields,"font_sha256":face.sha256,"size":[w,h],"visual_review":"not_verified"}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("task");p.add_argument("output");p.add_argument("--font",required=True);p.add_argument("--font-index",type=int,default=0);p.add_argument("--report",required=True);a=p.parse_args()
    try:
        task=ct.load(a.task);raw,e=render(task,L.FontFace(a.font,a.font_index));ct.publish({a.output:raw,a.report:ct.canonical(e)})
        print(json.dumps({"status":"rendered","visual_review":"not_verified"},ensure_ascii=False));return 0
    except (ValueError,OSError,KeyError,TypeError) as e:print(str(e),file=sys.stderr);return 2
if __name__=="__main__":sys.exit(main())
