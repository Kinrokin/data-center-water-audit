from html.parser import HTMLParser
from pathlib import Path
from shutil import copytree
import csv
import json
import sys
from tempfile import TemporaryDirectory
import unittest
import unicodedata
from unittest.mock import patch

from docx import Document
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "tools"))
import reproduce_calculations as calc
import build_publication as publication


class Reader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.content=[]
        self.links=[]
        self.ids=set()
        self.language=None
        self.scripts=0

    def handle_data(self, s):
        self.content.append(s)

    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if tag=="html":self.language=attrs.get("lang")
        if tag=="script":self.scripts+=1
        if tag=="a":self.links.append(attrs["href"])
        if "id" in attrs:self.ids.add(attrs["id"])


def normalized(text):
    return "".join(unicodedata.normalize("NFKC",text).split())


class EditionTests(unittest.TestCase):
    def test_original_source_readings_and_dimensions(self):
        vals=calc.source_inputs(ROOT)
        direct,indirect,total=calc.calculate(vals)
        self.assertEqual(tuple(f"{v:.2f}" for v in (direct,indirect,total)),("17.44","210.15","227.59"))
        with patch.object(calc,"L_PER_US_GAL",calc.D("3.78")),self.assertRaisesRegex(ValueError,"inch-based"):
            calc.calculate(vals)

    def test_published_csv_controls(self):
        for before,after in [("227.59","999.99"),("210.15,billion US gallons","210.15,billion liters"),("17.44,billion US gallons,United States 2023","17.44,billion US gallons,United States 2024")]:
            with self.subTest(after=after),TemporaryDirectory() as folder:
                dest=Path(folder);copytree(ROOT/"data",dest/"data")
                p=dest/"data/derived_metrics.csv";s=p.read_text();self.assertIn(before,s)
                p.write_text(s.replace(before,after),encoding="utf-8")
                with self.assertRaisesRegex(ValueError,"derived_metrics.csv"):calc.verify(dest)

    def test_source_locator_control(self):
        with TemporaryDirectory() as folder:
            dest=Path(folder);copytree(ROOT/"data",dest/"data")
            p=dest/"data/national_inputs.csv";p.write_text(p.read_text().replace("pdf#page=55","pdf#page=52"))
            with self.assertRaisesRegex(ValueError,"direct"):calc.source_inputs(dest)

    def test_illustration_keeps_source_period_and_unknowns(self):
        path=ROOT/"data/facility_observations.example.csv"
        self.assertEqual(calc.verify_observations(ROOT,path),3)
        with path.open() as f:rows=list(csv.DictReader(f))
        self.assertNotEqual(rows[0]["source_id"],rows[1]["source_id"])
        self.assertNotEqual(rows[0]["period_end"],rows[1]["period_end"])
        for new in ["0",""]:
            with TemporaryDirectory() as folder:
                sample=Path(folder)/"sample.csv"
                changed=[dict(r) for r in rows]
                if new=="0":changed[2]["value"]=new
                else:changed[0]["source_locator"]=new
                with sample.open("w",newline="") as f:
                    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(changed)
                with self.assertRaises(ValueError):calc.verify_observations(ROOT,sample)
        with TemporaryDirectory() as folder:
            p=Path(folder)/"zero.csv";p.write_text(path.read_text().replace("840000","0"))
            self.assertEqual(calc.verify_observations(ROOT,p),3)

    def test_static_reader_and_full_original_article(self):
        pages=publication.build_html(ROOT)
        for path, source in [(p,ROOT/p) for p in pages]:
            self.assertEqual(pages[path],source.read_text(encoding="utf-8"))
            reader=Reader();reader.feed(pages[path])
            self.assertEqual(reader.language,"en-US");self.assertEqual(reader.scripts,0)
            for url in reader.links:
                if url.startswith("#"):self.assertIn(url[1:],reader.ids)
                if not url.startswith(("#","https://")):self.assertTrue((source.parent/url.split("#")[0]).is_file())
            for n in (52,55,57):self.assertIn(calc.PRIMARY+f"#page={n}",reader.links)
        reader=Reader();reader.feed(pages["index.html"])
        source=publication.sections((ROOT/publication.ARTICLE).read_text(encoding="utf-8"))
        for paragraph in source:self.assertIn(paragraph,reader.content)
        self.assertEqual([p.text for p in Document(ROOT/publication.DOCX).paragraphs],source)

    def test_printed_editions_contain_article_and_links(self):
        for path,text_path in [(publication.ARTICLE_PDF,publication.ARTICLE),(publication.SOURCE_PDF,publication.SOURCES)]:
            pdf=PdfReader(ROOT/path)
            self.assertIn('/StructTreeRoot',pdf.trailer['/Root'])
            self.assertEqual(pdf.trailer['/Root']['/Lang'],"en-US")
            self.assertGreater(len(pdf.outline),0)
            links={a.get_object().get('/A',{}).get('/URI','') for page in pdf.pages for a in page.get('/Annots',[])}
            for n in (52,55,57):self.assertIn(calc.PRIMARY+f"#page={n}",links)
            all_text=normalized("".join(p.extract_text() for p in pdf.pages))
            for p in publication.sections((ROOT/text_path).read_text(encoding="utf-8")):
                if p.startswith("https://"):self.assertIn(p,links)
                else:self.assertIn(normalized(p),all_text,msg="Absent published passage: "+p[:50])

    def test_worked_calculation_reaches_exact_inputs_and_real_checker(self):
        pages=publication.build_html(ROOT)
        start=pages["index.html"]; evidence=pages[publication.SOURCE_HTML]
        self.assertIn(publication.link("See the calculation step by step",publication.SOURCE_HTML+"#calculation"),start)
        self.assertIn(publication.link("Download the nine published rows (CSV)","data/derived_metrics.csv"),start)
        worked=evidence.split('<h2 id="calculation">',1)[1].split('</section>',1)[0]
        for s in ("66 billion liters ÷ 3.785411784", "176 billion kWh", "4.52 liters per kWh",
                  "795.52 billion liters", "(66 + 795.52) billion liters", "227.59 billion US gallons",
                  "python analysis/reproduce_calculations.py", "../analysis/reproduce_calculations.py"):
            self.assertIn(s,worked)
        self.assertEqual([p for p in ("52","55","57") if calc.PRIMARY+"#page="+p in worked],["52","55","57"])
        printed=normalized("".join(p.extract_text() for p in PdfReader(ROOT/publication.SOURCE_PDF).pages))
        for phrase in ("(66 + 795.52) billion liters", "python analysis/reproduce_calculations.py"):
            self.assertIn(normalized(phrase),printed)

    def test_reader_tracks_a_changed_split_even_with_the_same_rounded_total(self):
        # Offset a 0.01 L/kWh shift with 1.76 billion direct liters.
        # The headline is identical. Both displayed components and the intermediate must change.
        values=calc.source_inputs(ROOT)
        values.update(direct=calc.D("67.76"), grid_intensity=calc.D("4.51"))
        with patch.object(publication,"source_inputs",return_value=values):
            pages=publication.build_html(ROOT)
        first=pages["index.html"].split('<article id="essay">')[0]
        worked=pages[publication.SOURCE_HTML].split('<h2 id="calculation">',1)[1].split('</section>',1)[0]
        self.assertIn("17.90 billion US gallons",first)
        self.assertIn("209.69 billion US gallons",first)
        self.assertIn("227.59 billion US gallons",first)
        self.assertIn("(67.76 + 793.76) billion liters",worked)
        self.assertNotIn("795.52 billion liters",worked)

    def test_release_receipt(self):
        self.assertEqual((ROOT/"analysis/reproduction_output.txt").read_text(encoding="utf-8"),calc.verify(ROOT))
        self.assertEqual((ROOT/"RELEASE_SHA256.txt").read_text(encoding="utf-8"),publication.manifest(ROOT))
        for name in ["data/derived_metrics.csv","data/national_inputs.csv","index.html","evidence/sources.html"]:
            self.assertIn(name,publication.RELEASE)
        self.assertEqual(len(publication.RELEASE),len(set(publication.RELEASE)))
