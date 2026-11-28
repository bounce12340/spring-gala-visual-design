"""Actual font-measured and raster regression tests. No external API."""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import unittest
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location("layered",ROOT/"scripts/render-layered.py")
renderer=importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)


def request(kind):
    return json.loads((ROOT/"examples"/f"layered-{kind}.json").read_text(encoding="utf-8"))


class LayeredTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=os.environ.get("GALA_TEST_FONT")
        index=int(os.environ.get("GALA_TEST_FONT_INDEX","0"))
        if not path:
            try:
                data=subprocess.run(["fc-match","-f","%{file}\n%{index}","Noto Serif CJK TC:style=Bold"],
                                    check=True,capture_output=True,text=True).stdout.splitlines()
                path,index=data[0],int(data[1])
            except (OSError,ValueError,IndexError,subprocess.CalledProcessError) as exc:
                raise unittest.SkipTest("A local Traditional Chinese font is required") from exc
        cls.face=renderer.FontFace(path,index)
        try:
            cls.face.check("繁體中文獎金")
        except ValueError as exc:
            raise unittest.SkipTest("Installed font has no required Traditional Chinese glyphs") from exc

    def render(self,kind):
        req=request(kind)
        return req,renderer.make_layout(req,self.face)

    def test_measured_prize(self):
        req,report=self.render("prize")
        self.assertTrue(renderer.verify_report(req,report))
        self.assertEqual(renderer.svg_fields(renderer.svg_tree(report,self.face)),req["fields"])

    def test_long_game_wrap_exact(self):
        req,report=self.render("game")
        self.assertGreater(len(req["fields"]["body3"]),21)
        self.assertEqual(len(report["fields"]["body3"]["lines"]),2)
        self.assertTrue(renderer.verify_report(req,report))
        for k,f in report["fields"].items():
            self.assertGreaterEqual(f["size"],renderer.load_layouts()["templates"]["game-rules"]["slots"][k]["min_size"])

    def test_boxes_inside_slots(self):
        for kind in ("prize","game"):
            req,report=self.render(kind)
            slots=renderer.load_layouts()["templates"][report["template"]]["slots"]
            for k,f in report["fields"].items():
                s=slots[k]
                for line in f["lines"]:
                    x1,y1,x2,y2=line["ink_box"]
                    self.assertGreaterEqual(x1,s["x"])
                    self.assertGreaterEqual(y1,s["y"])
                    self.assertLessEqual(x2,s["x"]+s["width"])
                    self.assertLessEqual(y2,s["y"]+s["height"])

    def test_brand_and_punctuation_preserved(self):
        tokens=renderer.text_tokens("進行 Kahoot! 快問快答，請選答案")
        self.assertIn("Kahoot!",tokens)
        lines=renderer.wrap_paragraph("甲乙丙，丁戊",lambda s:len(s)<=3)
        self.assertEqual("".join(lines),"甲乙丙，丁戊")
        self.assertFalse(any(l.startswith("，") for l in lines))

    def test_hard_break_preserved(self):
        req=request("game")
        req["fields"]["body3"]="請回答問題，\n選擇正確答案"
        report=renderer.make_layout(req,self.face)
        self.assertTrue(renderer.verify_report(req,report))
        self.assertEqual(renderer.svg_fields(renderer.svg_tree(report,self.face)),req["fields"])

    def test_extra_fields(self):
        req=request("prize")
        req["fields"]["date"]="虛構日期"
        with self.assertRaises(ValueError):
            renderer.make_layout(req,self.face)

    def test_wrong_template(self):
        req=request("game")
        req["template"]="prize-announcement"
        with self.assertRaises(ValueError):
            renderer.make_layout(req,self.face)

    def test_missing_fields(self):
        req=request("game")
        del req["fields"]["notice"]
        with self.assertRaises(ValueError):
            renderer.make_layout(req,self.face)

    def test_missing_glyph(self):
        req=request("prize")
        req["fields"]["amount"]="\U0010FFFF"
        with self.assertRaises(ValueError):
            renderer.make_layout(req,self.face)

    def test_overflow_rejected(self):
        req=request("game")
        req["fields"]["body3"]="完整內容"*100
        with self.assertRaises(ValueError):
            renderer.make_layout(req,self.face)

    def test_escaped_svg_roundtrip(self):
        req=request("prize")
        req["fields"]["title"]="A&B < C"
        report=renderer.make_layout(req,self.face)
        xml=ET.tostring(renderer.svg_tree(report,self.face).getroot())
        self.assertEqual(renderer.svg_fields(ET.ElementTree(ET.fromstring(xml))),req["fields"])

    def test_pixel_regression(self):
        req,a=self.render("prize")
        req["fields"]["amount"]="$12,000"
        b=renderer.make_layout(req,self.face)
        pa,pb=renderer.png_bytes(a,self.face),renderer.png_bytes(b,self.face)
        self.assertNotEqual(pa,pb)
        self.assertEqual(renderer.compare_revision(a,b,["amount"],pa,pb,expected=req,face=self.face)["outside_box_pixels"],"pass")
        self.assertEqual(renderer.compare_revision(a,b,["amount"],pa,pb,expected=req,face=self.face)["status"],"pass")

    def test_pixel_tampering_rejected(self):
        req,a=self.render("prize")
        pa=renderer.png_bytes(a,self.face)
        im=Image.open(io.BytesIO(pa)).convert("RGBA")
        ImageDraw.Draw(im).rectangle((0,0,30,30),fill="#000000")
        out=io.BytesIO();im.save(out,format="PNG")
        self.assertEqual(renderer.compare_revision(a,a,["amount"],pa,out.getvalue(),expected=req,face=self.face)["status"],"fail")

    def test_locked_text_rejected(self):
        req,a=self.render("prize")
        req["fields"]["stage"]="第二關結束"
        b=renderer.make_layout(req,self.face)
        self.assertIn("locked:stage",renderer.compare_revision(a,b,["amount"],expected=req,face=self.face)["differences"])

    def test_png_dimensions_and_background(self):
        for kind in ("prize","game"):
            _,report=self.render(kind)
            im=Image.open(io.BytesIO(renderer.png_bytes(report,self.face))).convert("RGB")
            self.assertEqual(im.size,(1600,900))
            r,g,b=im.getpixel((10,10))
            self.assertGreater(min(r,g,b),175)  # Warm ivory, not the failed black raster.
            self.assertGreaterEqual(r,b)


if __name__=="__main__":
    unittest.main()
