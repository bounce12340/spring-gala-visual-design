"""v2.2 private master replay, bounded patch and original vector assets."""
import hashlib
import importlib.util
import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location("replay",ROOT/"scripts/replay-master.py")
replay=importlib.util.module_from_spec(spec);spec.loader.exec_module(replay)


def encode(im):
    buf=io.BytesIO();im.save(buf,format="PNG");return buf.getvalue()


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.im=Image.new("RGBA",(100,60),"#FBF6EA")
        ImageDraw.Draw(self.im).rectangle((20,20,59,39),fill="#542078")
        self.data=encode(self.im)
        (self.root/"master.png").write_bytes(self.data)
        self.master={"template":"prize","revision":"r1","status":"candidate",
                     "approval_evidence":None,"source":"master.png","sha256":replay.sha(self.data),
                     "size":[100,60],"fields":{"amount":"10,000","title":"獎金"},
                     "editable":{"amount":[20,20,40,20]}}
        self.req={"template":"prize","revision":"r1","allow_candidate":True,
                  "fields":dict(self.master["fields"])}

    def patch(self):
        p=Image.new("RGBA",(40,20),"#801C35")
        data=encode(p)
        (self.root/"patch.png").write_bytes(data)
        self.req["fields"]["amount"]="12,000"
        self.req["patches"]={"amount":{"path":"patch.png","sha256":replay.sha(data),
                           "source_sha256":self.master["sha256"],"old":"10,000","new":"12,000"}}

    def run_replay(self):
        return replay.execute(self.root,self.master,self.req)

    def test_exact_byte_identity(self):
        data,evidence=self.run_replay()
        self.assertEqual(data,self.data)
        self.assertTrue(evidence["byte_identity"])
        self.assertEqual(evidence["visual_review"],"not_verified")
        self.assertEqual(evidence["master_status"],"candidate")

    def test_candidate_not_implicit(self):
        del self.req["allow_candidate"]
        with self.assertRaises(ValueError):self.run_replay()

    def test_approval_evidence_required(self):
        self.master["status"]="approved"
        with self.assertRaises(ValueError):self.run_replay()

    def test_wrong_identity(self):
        self.req["template"]="game"
        with self.assertRaises(ValueError):self.run_replay()

    def test_wrong_revision(self):
        self.req["revision"]="r2"
        with self.assertRaises(ValueError):self.run_replay()

    def test_tampered_source(self):
        self.master["sha256"]="0"*64
        with self.assertRaises(ValueError):self.run_replay()

    def test_unsafe_source_path(self):
        self.master["source"]="../outside.png"
        with self.assertRaises(ValueError):self.run_replay()

    def test_fields_complete(self):
        self.req["fields"].pop("title")
        with self.assertRaises(ValueError):self.run_replay()

    def test_patch_exact_outside(self):
        self.patch()
        data,evidence=self.run_replay()
        self.assertNotEqual(data,self.data)
        self.assertTrue(replay.outside_equal(self.im,replay.png_image(data),[(20,20,60,40)]))
        self.assertEqual(evidence["mode"],"bounded_patch")
        self.assertEqual(evidence["content_review"],"not_verified")

    def test_patch_old_value(self):
        self.patch();self.req["patches"]["amount"]["old"]="9,000"
        with self.assertRaises(ValueError):self.run_replay()

    def test_patch_wrong_dimensions(self):
        self.patch();self.master["editable"]["amount"]=[20,20,41,20]
        with self.assertRaises(ValueError):self.run_replay()

    def test_patch_locked_field(self):
        self.patch();self.master["editable"]={}
        with self.assertRaises(ValueError):self.run_replay()

    def test_patch_out_of_bounds(self):
        self.patch();self.master["editable"]["amount"]=[90,20,40,20]
        with self.assertRaises(ValueError):self.run_replay()

    def test_unchanged_patch_rejected(self):
        self.patch()
        data=encode(self.im.crop((20,20,60,40)))
        (self.root/"patch.png").write_bytes(data)
        self.req["patches"]["amount"]["sha256"]=replay.sha(data)
        with self.assertRaises(ValueError):self.run_replay()

    def test_outside_alpha_change_detected(self):
        other=self.im.copy();other.putpixel((0,0),(251,246,234,0))
        self.assertFalse(replay.outside_equal(self.im,other,[(20,20,60,40)]))


class PremiumTests(unittest.TestCase):
    def test_six_original_assets_render(self):
        import cairosvg
        files=sorted((ROOT/"assets/premium").glob("*.svg"))
        self.assertEqual(len(files),6)
        for path in files:
            with self.subTest(asset=path.name):
                root=ET.parse(path).getroot()
                self.assertEqual(root.get("viewBox"),"0 0 240 240")
                self.assertFalse(any(n.tag.split("}")[-1] in {"image","use","text","script","foreignObject"} for n in root.iter()))
                png=cairosvg.svg2png(bytestring=path.read_bytes(),unsafe=False)
                im=Image.open(io.BytesIO(png)).convert("RGBA")
                self.assertEqual(im.size,(240,240))
                self.assertIsNotNone(im.getchannel("A").getbbox())
                self.assertEqual(im.getpixel((0,0))[3],0)


if __name__=="__main__":unittest.main()
