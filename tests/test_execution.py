"""Execution integrity tests: synthetic provider, no native API."""
import copy,importlib.util,tempfile,unittest
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parent.parent
def mod(n):
    s=importlib.util.spec_from_file_location("v24_"+n,ROOT/"scripts"/(n+".py"))
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
G=mod("task-gate");D=mod("validate-content");N=mod("generation-adapter");L=mod("language-review")
ct=G.ct
def req(kind="event-cover",content=None,count=1):
    return {"template":kind,"canvas":{"aspect_ratio":"16:9","width":1600,"height":900},"content":content or {"title":"團體獎"},"constraints":{"output_count":count}}
def picture(path,color="white"):Image.new("RGB",(1600,900),color).save(path);return path
def report(edit=False,series=False):
    q=ct.load(ROOT/"examples/qa-report.json");q.update(edit_task=edit,series_task=series)
    for key,applies in (("editing_precision",edit),("series_consistency",series)):
        if not applies:q["scores"][key].update(status="not_applicable",score=None,evidence="not applicable to fixture")
    for key,applies in (("locked_elements",edit),("series_consistency",series)):
        if not applies:q["verification"][key].update(status="not_applicable",evidence="not applicable to fixture")
    return q
class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.d=Path(self.temp.name)
        self.ref=picture(self.d/"reference.png");self.out=picture(self.d/"out.png","navy")
    def edit_request(self):
        r=req();r["edit"]={"locked":["background"],"editable":["content.title"]};return r
    def test_edit_needs_reference(self):
        with self.assertRaises(ValueError):G.compile_task(self.edit_request())
    def test_reference_every_stage(self):
        t=G.compile_task(req(),self.ref)
        for op in (lambda:G.validate_task(t),lambda:G.check_exports(t,[self.out]),lambda:G.bind_evidence(t,report(series=True),[self.out]),lambda:N.prepare(t)):
            with self.assertRaises(ValueError):op()
        self.assertEqual(G.check_exports(t,[self.out],reference=self.ref)[0]["size"],[1600,900])
    def test_reference_changed(self):
        t=G.compile_task(req(),self.ref);picture(self.ref,"red")
        with self.assertRaises(ValueError):G.check_exports(t,[self.out],reference=self.ref)
    def test_edit_false_na(self):
        t=G.compile_task(self.edit_request(),self.ref)
        with self.assertRaises(ValueError):G.bind_evidence(t,report(series=True),[self.out],reference=self.ref)
        self.assertEqual(G.bind_evidence(t,report(True,True),[self.out],reference=self.ref)["delivery_status"],"not_verified")
    def test_series_false_na(self):
        r=req();r["series_id"]="synthetic-series";t=G.compile_task(r)
        with self.assertRaises(ValueError):G.bind_evidence(t,report(),[self.out])
    def test_single_report_cannot_cover_batch(self):
        t=G.compile_task(req(count=2));p=picture(self.d/"other.png","red")
        with self.assertRaises(ValueError):G.bind_evidence(t,report(series=True),[self.out,p])
    def test_wrong_template_field(self):
        r=req();r["content"]["awards"]=[{"rank":"第一名","amount":100}]
        self.assertTrue(D.validate(r))
    def test_flow_direction(self):
        r=req("event-flow",{"title":"流程","steps":[{"label":"第一","detail":"集合"}],"direction":"right-to-left"})
        self.assertTrue(D.validate(r));r["content"]["direction"]="left-to-right";self.assertFalse(D.validate(r))
    def test_language_lint(self):
        for text in ("第一关结束","播放视频"):
            r=req(content={"title":text});self.assertTrue(D.validate(r));self.assertEqual(L.review(r)["status"],"fail")
    def test_verbatim_exception(self):
        r=req(content={"title":"第一关结束"});r["language"]={"exceptions":[{"path":"content.title","text":"第一关结束","reason":"explicit quotation"}]}
        self.assertFalse(D.validate(r));self.assertEqual(L.review(r)["status"],"not_verified")
        r["content"]["title"]="第二关结束";self.assertTrue(D.validate(r))
    def test_explicit_verbatim_mode(self):
        r=req(content={"title":"第一关结束"});r["language"]={"locale":"verbatim"};self.assertFalse(D.validate(r))
    def test_no_false_language_certification(self):
        self.assertEqual(L.review(req())["status"],"not_verified")
    def test_adapter(self):
        t=G.compile_task(req(),self.ref);seen={}
        def provider(**kwargs):
            seen.update(kwargs);return {"task_sha256":kwargs["task_sha256"],"files":[self.out]}
        r=N.invoke(t,provider,self.ref)
        self.assertEqual(seen["prompt"],t["prompt"]);self.assertEqual(seen["reference_bytes"],self.ref.read_bytes())
        self.assertEqual(set(seen),{"task_id","task_sha256","prompt","reference_bytes","output_count","canvas"})
        self.assertEqual(r["delivery_status"],"not_verified");self.assertEqual(r["isolation_status"],"not_verified")
    def test_adapter_stale_response(self):
        t=G.compile_task(req())
        with self.assertRaises(ValueError):N.invoke(t,lambda **kw:{"task_sha256":"old","files":[self.out]})
    def test_batch_order_and_duplicate(self):
        b=N.split_batch([{"request":req(content={"title":"團體獎"})},{"request":req(content={"title":"個人獎"})}],"synthetic-series")
        self.assertNotIn("團體獎",b["tasks"][1]["prompt"])
        p=picture(self.d/"other.png","red");rows=[{"task_sha256":t["task_sha256"],"files":[f]} for t,f in zip(b["tasks"],[self.out,p])]
        self.assertEqual(N.inspect_batch(b,rows)["delivery_status"],"not_verified")
        with self.assertRaises(ValueError):N.inspect_batch(b,rows[::-1])
        rows[1]["files"]=[self.out]
        with self.assertRaises(ValueError):N.inspect_batch(b,rows)
    def test_batch_missing_output(self):
        b=N.split_batch([{"request":req()}],"synthetic-series")
        with self.assertRaises(ValueError):N.inspect_batch(b,[])
    def test_input_copy(self):
        r=req();t=G.compile_task(r);r["content"]["title"]="changed";G.validate_task(t)
        self.assertEqual(t["request"]["content"]["title"],"團體獎")
    def test_single_workflow(self):
        s=(ROOT/"SKILL.md").read_text();self.assertEqual(s.count("## 唯一執行順序"),1)
        self.assertEqual([s.index("### G"+str(i)) for i in range(5)],sorted(s.index("### G"+str(i)) for i in range(5)))
if __name__=="__main__":unittest.main()
