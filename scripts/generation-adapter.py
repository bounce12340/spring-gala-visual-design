"""Provider-neutral generation interface. No native service bundled."""
import copy,importlib.util,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import contracts as ct
spec=importlib.util.spec_from_file_location("gala_gate",Path(__file__).with_name("task-gate.py"))
G=importlib.util.module_from_spec(spec);spec.loader.exec_module(G)

def prepare(task,reference=None):
    G.validate_task(task,reference)
    data=Path(reference).read_bytes() if reference is not None else None
    if data is not None and ct.sha(data)!=task["reference"]["sha256"]:raise ValueError("Reference changed during preparation")
    return {"task_id":task["task_id"],"task_sha256":task["task_sha256"],"prompt":task["prompt"],
            "reference_bytes":data,"output_count":task["request"]["constraints"]["output_count"],
            "canvas":copy.deepcopy(task["request"]["canvas"])}

def invoke(task,provider,reference=None):
    """Authorized host must provide an actual fresh-request provider. No provider is inferred."""
    result=provider(**prepare(task,reference))
    if not isinstance(result,dict) or result.get("task_sha256")!=task["task_sha256"]:
        raise ValueError("Provider response task identity mismatch")
    if not isinstance(result.get("files"),list):raise ValueError("Provider response files required")
    artifacts=G.check_exports(task,result["files"],reference=reference)
    return {"task_sha256":task["task_sha256"],"artifacts":artifacts,"isolation_status":"not_verified",
            "visual_review":"not_verified","delivery_status":"not_verified"}

def split_batch(requests,series_id):
    if not ct.nonblank(series_id) or not isinstance(requests,list) or not requests:raise ValueError("Nonempty series and requests required")
    tasks=[]
    for item in requests:
        r=copy.deepcopy(item["request"])
        if r["constraints"]["output_count"]!=1:raise ValueError("One output per batch member")
        if r.get("series_id",series_id)!=series_id:raise ValueError("Series identity mismatch")
        r["series_id"]=series_id
        tasks.append(G.compile_task(r,item.get("reference")))
    return {"series_id":series_id,"tasks":tasks,"batch_sha256":ct.sha(ct.canonical([t["task_sha256"] for t in tasks]))}

def inspect_batch(batch,results):
    tasks=batch["tasks"]
    if len(tasks)!=len(results) or not tasks:raise ValueError("Wrong batch count")
    ids=[t["task_sha256"] for t in tasks]
    if len(set(ids))!=len(ids) or batch["batch_sha256"]!=ct.sha(ct.canonical(ids)):raise ValueError("Batch identity mismatch")
    if any(t["request"].get("series_id")!=batch["series_id"] or t["request"]["constraints"]["output_count"]!=1 for t in tasks):raise ValueError("Series or output count mismatch")
    records=[]
    for task,result in zip(tasks,results):
        if result.get("task_sha256")!=task["task_sha256"]:raise ValueError("Batch order or task mismatch")
        records.extend(G.check_exports(task,result["files"],reference=result.get("reference")))
    if len({x["sha256"] for x in records})!=len(records):raise ValueError("Duplicate output across tasks")
    return {"artifacts":records,"structure_status":"pass","series_visual_review":"not_verified","delivery_status":"not_verified"}
