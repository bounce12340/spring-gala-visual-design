"""Shared strict JSON, version and evidence helpers (stdlib only)."""
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from gala import __version__ as VERSION

def unique_pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise ValueError("Duplicate JSON key: "+k)
        result[k]=v
    return result

def reject_constant(value):
    raise ValueError("Non-finite number: "+value)

def loads(text):
    return json.loads(text,object_pairs_hook=unique_pairs,parse_constant=reject_constant)

def load(path):
    return loads(Path(path).read_text(encoding="utf-8"))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical(data):
    return json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")

def nonblank(s):
    return isinstance(s,str) and bool(s.strip())

def normalized(s):
    return unicodedata.normalize("NFKC",s).strip().casefold()

def overlaps(a,b):
    return a==b or a.startswith(b+".") or b.startswith(a+".")

def rect_overlap(a,b):
    return a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3]

def valid_hash(s):
    return isinstance(s,str) and re.fullmatch(r"[0-9a-f]{64}",s) is not None

def publish(outputs):
    paths=[Path(p) for p in outputs]
    if len({p.resolve() for p in paths})!=len(paths) or any(p.exists() or not p.parent.is_dir() for p in paths):
        raise ValueError("Output destinations must be distinct, new and have existing parents")
    made=[]
    try:
        for p,data in zip(paths,outputs.values()):
            with p.open("xb") as f:
                made.append(p)
                f.write(data)
    except BaseException:
        for p in reversed(made):p.unlink(missing_ok=True)
        raise

def amount_string(s):
    return isinstance(s,str) and re.fullmatch(r"(?:NT\$|\$|TWD )?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?: 元|元)?",s) is not None
