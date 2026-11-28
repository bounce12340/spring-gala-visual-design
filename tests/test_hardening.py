import copy,importlib.util,io,json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from PIL import Image,PngImagePlugin
ROOT=Path(__file__).resolve().parent.parent
def mod(n):
    spec=importlib.util.spec_from_file_location("hard_"+n,ROOT/"scripts"/(n+".py"))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
D=mod("validate-content");Q=mod("evaluate-quality");L=mod("render-layered");P=mod("replay-master")
G=mod("task-gate");A=mod("render-adaptive");B=mod("build-package");V=mod("validate-skill")
ct=G.ct
def fixture(n):return ct.load(ROOT/"examples"/n)
def req(kind,content,canvas=None):
    return {"template":kind,"canvas":canvas or {"aspect_ratio":"16:9","width":1600,"height":900},"content":content,"constraints":{"output_count":1}}
def face():
    p=os.getenv("GALA_TEST_FONT")
    i=int(os.getenv("GALA_TEST_FONT_INDEX","0"))
    if not p:
        r=subprocess.run(["fc-match","-f","%{file}\n%{index}","Noto Serif CJK TC:style=Bold"],capture_output=True,text=True,check=True).stdout.splitlines()
        p,i=r[0],int(r[1])
    return L.FontFace(p,i)

class DataTests(unittest.TestCase):
    def test_empty_tasks(self):
        for k in ("event-cover","game-rules","game-video","event-flow","queue-guidance","general-notice"):
            self.assertTrue(D.validate(req(k,{})),k)
    def test_duplicate_rank(self):
        r=fixture("design-request.json");r["content"]["awards"]*=2;self.assertTrue(D.validate(r))
    def test_duplicate_breakdown(self):
        r=fixture("design-request.json");r["content"]["awards"][0]["breakdown"][1]["label"]="禮券";self.assertTrue(D.validate(r))
    def test_rank_interval_overlap(self):
        r=req("prize-ranking",{"title":"獎金","awards":[{"rank":"2-4名","amount":10},{"rank":"3名","amount":20}]})
        self.assertTrue(D.validate(r))
    def test_whitespace(self):
        r=fixture("design-request.json");r["content"]["awards"][0]["rank"]=" ";self.assertTrue(D.validate(r))
    def test_no_numeric_bypass(self):
        r=fixture("design-request.json");r["constraints"]["verify_all_numbers"]=False;self.assertTrue(D.validate(r))
    def test_nested_lock(self):
        r=fixture("design-request.json");r["edit"]={"locked":["content.awards"],"editable":["content.awards.0.amount"]};self.assertTrue(D.validate(r))
    def test_unknown_field(self):
        r=fixture("design-request.json");r["content"]["awards"][0]["amunt"]=99;self.assertTrue(D.validate(r))
    def test_duplicate_json(self):
        with self.assertRaises(ValueError):ct.loads('{"amount":1,"amount":2}')
    def test_print_ratio(self):
        r=req("queue-guidance",{"title":"領取動線","direction":"left-to-right","items":["原味"]},{"aspect_ratio":"3:2","width":1536,"height":1024,"paper_size":"A3","orientation":"landscape","dpi":300})
        self.assertTrue(D.validate(r))
    def test_tiny_image(self):
        r=fixture("design-request.json");r["canvas"]={"aspect_ratio":"16:9","width":2,"height":1};self.assertTrue(D.validate(r))
    def test_new_template_types(self):
        self.assertFalse(D.validate(req("prize-ranking",{"title":"獎金","awards":[{"rank":"第二名","amount":10},{"rank":"第一名","amount":20}]})))
        self.assertFalse(D.validate(req("game-video",{"title":"遊戲","rules":["集合"],"video_region":[60,200,640,360]})))
    def test_amount_display(self):
        for v in ("ABC","$-5000","$9000"):
            r=fixture("design-request.json");r["content"]["awards"][0]["amount_text"]=v;self.assertTrue(D.validate(r))

class PolicyTests(unittest.TestCase):
    def test_low_dimension(self):
        for key,val in [("information_accuracy",70),("style_compliance",40)]:
            q=fixture("qa-report.json")
            for f in q["scores"].values():f["score"]=100
            q["scores"][key]["score"]=val
            self.assertEqual(Q.evaluate(q)["policy_status"],"fail")
    def test_wrong_version(self):
        q=fixture("qa-report.json");q["skill_version"]="0.0.0"
        with self.assertRaises(ValueError):Q.evaluate(q)
    def test_blank_artifact(self):
        q=fixture("qa-report.json");q["artifact_id"]=" "
        with self.assertRaises(ValueError):Q.evaluate(q)
    def test_resolved_without_evidence(self):
        q=fixture("qa-report.json");q["defects"][0].update(severity="critical",status="resolved")
        self.assertEqual(Q.evaluate(q)["policy_status"],"fail")
    def test_user_rejection(self):
        q=fixture("qa-report.json");q["user_approval"]="rejected";self.assertEqual(Q.evaluate(q)["delivery_status"],"fail")
    def test_policy_not_delivery(self):
        q=fixture("qa-report.json");q["review_type"]="independent-agent"
        self.assertEqual(Q.evaluate(q)["policy_status"],"pass")
        self.assertEqual(Q.evaluate(q)["delivery_status"],"not_verified")

class RenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.face=face()
    def setUp(self):
        self.r=fixture("layered-prize.json");self.a=L.make_layout(self.r,self.face)
    def test_offcanvas(self):
        b=copy.deepcopy(self.a);b["fields"]["amount"]["lines"][0]["x"]=5000
        self.assertFalse(L.verify_report(self.r,b,self.face))
        with self.assertRaises(ValueError):L.png_bytes(b,self.face)
    def test_stale_hash(self):
        b=copy.deepcopy(self.a);b["art_sha256"]="0"*64;self.assertFalse(L.verify_report(self.r,b))
    def test_source_mismatch(self):
        b=copy.deepcopy(self.a);b["fields"]["amount"]["source"]="$99,000";self.assertFalse(L.verify_report(self.r,b))
    def test_font_mismatch(self):
        b=copy.deepcopy(self.a);b["font"]["sha256"]="0"*64
        with self.assertRaises(ValueError):L.png_bytes(b,self.face)
    def test_duplicate_svg(self):
        t=L.svg_tree(self.a,self.face);g=next(n for n in t.iter() if n.get("id")=="editable-text");g.append(copy.deepcopy(g[0]))
        with self.assertRaises(ValueError):L.svg_fields(t)
    def test_revision_wrong_and_unchanged(self):
        r=copy.deepcopy(self.r);r["fields"]["amount"]="$12,000"
        w=copy.deepcopy(r);w["fields"]["amount"]="$99,000";b=L.make_layout(w,self.face)
        for after in (self.a,b):
            self.assertEqual(L.compare_revision(self.a,after,["amount"],expected=r,face=self.face)["status"],"fail")
    def test_unrelated_images(self):
        r=copy.deepcopy(self.r);r["fields"]["amount"]="$12,000";b=L.make_layout(r,self.face)
        raw=io.BytesIO();Image.new("RGB",(1600,900),"white").save(raw,format="PNG")
        self.assertEqual(L.compare_revision(self.a,b,["amount"],raw.getvalue(),raw.getvalue(),expected=r,face=self.face)["status"],"fail")
        self.assertEqual(L.compare_revision(self.a,b,["amount"],expected=r,face=self.face)["status"],"not_verified")
    def test_adaptive_queue(self):
        r=req("queue-guidance",{"title":"領取動線","direction":"left-to-right","notice":"排隊時可先挑選口味","items":[{"label":v,"shape":"eclair" if i>=6 else "round-pastry"} for i,v in enumerate(["香草","藍莓","可可","蜂蜜","奶油","檸檬","香草閃電","可可閃電"])]},{"aspect_ratio":"140:99","width":4961,"height":3508,"purpose":"print","paper_size":"A3","orientation":"landscape","dpi":300})
        task=G.compile_task(r);raw,e=A.render(task,self.face)
        self.assertEqual(len([k for k in e["fields"] if k.startswith("item")]),8)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"queue.png";p.write_bytes(raw);self.assertEqual(G.check_exports(task,[p])[0]["size"],[4961,3508])
    def test_adaptive_flow(self):
        vals=[("個人獎","5,100"),("團體一","趣味問答"),("個人獎","7,200"),("團體二","猜歌"),("個人獎","8,300"),("團體三","自然遊戲"),("個人獎","11,000/15,000"),("團體四","快問快答")]
        task=G.compile_task(req("event-flow",{"title":"遊戲流程","steps":[{"label":a,"detail":b} for a,b in vals]}))
        raw,e=A.render(task,self.face)
        self.assertEqual(e["fields"]["detail6"]["source"],"11,000/15,000")
    def test_adaptive_ranking(self):
        task=G.compile_task(req("prize-ranking",{"title":"本關獲得獎金","awards":[{"rank":"2-4名","amount":17000,"amount_text":"$17,000"},{"rank":"冠軍","amount":20000,"amount_text":"$20,000"}]}))
        raw,e=A.render(task,self.face)
        self.assertEqual(e["fields"]["amount1"]["source"],"$20,000")
    def test_adaptive_video(self):
        task=G.compile_task(req("game-video",{"title":"遊戲規則","rules":["集合","回答問題"],"video_region":[60,200,640,360]}))
        raw,e=A.render(task,self.face)
        self.assertEqual(Image.open(io.BytesIO(raw)).getpixel((380,380)),(255,255,255))

class ExtraTests(unittest.TestCase):
    def test_invalid_direct_amount(self):
        r=fixture("layered-prize.json")
        for v in ("ABC","$-12,000"):
            r["fields"]["amount"]=v
            with self.assertRaises(ValueError):L.make_layout(r,face())
    def test_print_normalize(self):
        N=mod("normalize-print");b=io.BytesIO();Image.new("RGB",(1536,1024),"white").save(b,format="PNG")
        with self.assertRaises(ValueError):N.normalize(b.getvalue(),"A3","landscape",300)
        raw,e=N.normalize(b.getvalue(),"A3","landscape",300,allow_upsample=True)
        self.assertTrue(e["upsampled"]);self.assertLess(e["effective_source_dpi"],300)
        im=Image.open(io.BytesIO(raw));self.assertEqual(im.size,(4961,3508));self.assertAlmostEqual(im.info["dpi"][0],300,places=1)
    def test_canonical_task_even_rehashed(self):
        t=G.compile_task(req("event-cover",{"title":"活動"}));t["prompt"]="unrelated"
        t["task_sha256"]=ct.sha(ct.canonical({k:v for k,v in t.items() if k!="task_sha256"}))
        with self.assertRaises(ValueError):G.validate_task(t)

class SecurityTests(unittest.TestCase):
    def test_publish_preflight(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"one.svg"
            with self.assertRaises(ValueError):ct.publish({p:b"one",Path(d)/"missing"/"two.png":b"two"})
            self.assertFalse(p.exists())
    def test_symlink_package(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"repo";shutil.copytree(ROOT,p,ignore=shutil.ignore_patterns("dist","__pycache__"))
            f=p/"assets/premium";private=p/"private/premium";private.parent.mkdir();f.rename(private);f.symlink_to(private,target_is_directory=True)
            with self.assertRaises((ValueError,OSError)):B.build(p,p/"dist")
    def test_geometry_and_svg_defects(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"repo";shutil.copytree(ROOT,p,ignore=shutil.ignore_patterns("dist","__pycache__"))
            cfg=p/"assets/layered/layouts.json";orig=ct.load(cfg)
            for change in ("overlap","style","size"):
                q=copy.deepcopy(orig);slots=q["templates"]["prize-announcement"]["slots"]
                if change=="overlap":slots["amount"]=copy.deepcopy(slots["title"])
                elif change=="style":slots["amount"]["style"]="unknown"
                else:slots["amount"]["max_size"]=500000
                cfg.write_text(json.dumps(q));self.assertTrue(V.validate(p),change)
            cfg.write_text(json.dumps(orig))
            f=p/"assets/layered/prize-announcement.svg";s=f.read_text()
            for bad in [s.replace("url(#purple)","url(#missing)",1),s.replace("</defs>",'<linearGradient id="purple"/></defs>',1)]:
                f.write_text(bad);self.assertTrue(V.validate(p))
    def test_task_binding(self):
        with tempfile.TemporaryDirectory() as d:
            r=req("event-cover",{"title":"活動"});task=G.compile_task(r);p=Path(d)/"a.png";Image.new("RGB",(1600,900),"white").save(p)
            q=fixture("qa-report.json");q.update(edit_task=False,series_task=False)
            for key in ("editing_precision","series_consistency"):q["scores"][key].update(status="not_applicable",score=None,evidence="single new task")
            for key in ("locked_elements","series_consistency"):q["verification"][key].update(status="not_applicable",evidence="single new task")
            b=G.bind_evidence(task,q,[p]);self.assertEqual(b["delivery_status"],"not_verified")
            att={**b["expected_binding"],"skill_version":ct.VERSION,"report_sha256":b["report_sha256"],"status":"pass","reviewer":"fictional test reviewer","evidence":"synthetic protocol fixture"}
            digest=ct.sha(ct.canonical(att))
            bound=G.verify_attestation(task,q,[p],att,trusted_attestation_sha256=digest)
            self.assertEqual(bound["delivery_status"],"not_verified")
            self.assertEqual(bound["evidence_status"],"bound")
            Image.new("RGB",(1600,900),"black").save(p)
            with self.assertRaises(ValueError):G.verify_attestation(task,q,[p],att,trusted_attestation_sha256=digest)
    def test_dpi_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"p.png";Image.new("RGB",(842,595)).save(p)
            task=G.compile_task(req("general-notice",{"title":"公告","required_text":["集合"]},{"aspect_ratio":"99:70","width":842,"height":595,"paper_size":"A4","orientation":"landscape","dpi":72}))
            with self.assertRaises(ValueError):G.check_exports(task,[p])
    def test_task_prompt_tamper(self):
        task=G.compile_task(req("event-cover",{"title":"活動"}));task["prompt"]="unrelated"
        with self.assertRaises(ValueError):G.validate_task(task)
    def test_export_wrong_count_dpi_ratio(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.png";Image.new("RGB",(1536,1024)).save(p)
            t=G.compile_task(req("event-cover",{"title":"活動"}))
            for files in ([],[p,p],[p]):
                with self.assertRaises(ValueError):G.check_exports(t,files)
    def test_patch_overlap_full_and_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);im=Image.new("RGBA",(100,60),"white")
            info=PngImagePlugin.PngInfo();info.add_text("Description","synthetic")
            buf=io.BytesIO();im.save(buf,format="PNG",dpi=(300,300),pnginfo=info);raw=buf.getvalue();(root/"src.png").write_bytes(raw)
            b=io.BytesIO();Image.new("RGBA",(40,20),"black").save(b,format="PNG");patch=b.getvalue();(root/"patch.png").write_bytes(patch)
            m={"template":"prize","revision":"r1","status":"candidate","source":"src.png","sha256":ct.sha(raw),"size":[100,60],"fields":{"amount":"10","title":"獎金"},"editable":{"amount":[20,20,40,20],"title":[45,20,25,20]}}
            r={"template":"prize","revision":"r1","allow_candidate":True,"fields":{"amount":"12","title":"獎金"},"patches":{"amount":{"path":"patch.png","sha256":ct.sha(patch),"source_sha256":ct.sha(raw),"old":"10","new":"12"}}}
            with self.assertRaises(ValueError):P.execute(root,m,r)
            m["editable"]["amount"]=[0,0,100,60]
            with self.assertRaises(ValueError):P.execute(root,m,r)
            m["editable"]={"amount":[20,20,40,20],"title":[70,20,20,20]}
            out,e=P.execute(root,m,r);meta=Image.open(io.BytesIO(out)).info
            self.assertAlmostEqual(meta["dpi"][0],300,places=1);self.assertEqual(meta["Description"],"synthetic")
    def test_approval_requires_trusted_digest(self):
        m={"status":"approved","approval_evidence":" "}
        with self.assertRaises(ValueError):P.execute(Path("."),m,{})

if __name__=="__main__":unittest.main()
