"""Produce and verify the static reading editions from the signed, dated article and notes."""
import argparse
import hashlib
from html import escape
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "analysis"))
from reproduce_calculations import L_PER_US_GAL, PRIMARY, calculate, source_inputs, verify

ARTICLE = "article/ARTICLE_FOR_COPYING.txt"
SOURCES = "evidence/SOURCES_AND_CALCULATIONS.txt"
ARTICLE_PDF = "article/About_That_228_Billion_Gallons.pdf"
SOURCE_PDF = "evidence/Sources_and_Calculations.pdf"
DOCX = "article/About_That_228_Billion_Gallons.docx"
SOURCE_HTML = "evidence/sources.html"
SITE = "https://kinrokin.github.io/data-center-water-audit/"
RELEASE = [ARTICLE, SOURCES, ARTICLE_PDF, SOURCE_PDF, DOCX, "index.html", SOURCE_HTML,
           "evidence/SOURCE_REGISTER.json", "analysis/reproduce_calculations.py", "analysis/reproduction_output.txt",
           "data/national_inputs.csv", "data/derived_metrics.csv", "data/facility_audit_schema.csv",
           "data/facility_observations.example.csv", "data/LOCAL_OBSERVATIONS.md", "tools/build_publication.py",
           "README.md", "methods/DECISION_FRAMEWORK.md", "methods/DEFINITIONS.md", "methods/LIMITATIONS.md"]
ARTICLE_CITES = {
    "Where the 228 billion came from":[1,2], "Whose water are we talking about?":[1,3,4,5],
    "The backup is part of the proposal":[6], "Build something that fits the source":[7,8,9,10,11],
    "Those 22 minutes belong to somebody":[12,13,14,15], "What did it replace?":[18,20],
    "I work on these systems. Check mine too.":[16,17], "Who agreed to the bill?":[19],
    "The restriction needs a reason too":[19,21], "Where I land":[19,21],
}
CSS = """
:root{color:#21323b;background:#fff;font:17px/1.62 system-ui,Arial,sans-serif}*{box-sizing:border-box}
body{margin:0}main{max-width:49rem;padding:2.1rem 1.25rem 4rem;margin:auto}
h1,h2,h3{font-family:Georgia,serif;color:#193f45;line-height:1.18}h1{font-size:clamp(2.2rem,6vw,3.9rem);margin:.75rem 0}
h2{font-size:1.65rem;margin:2.2rem 0 .65rem}h3{font-size:1.24rem}p{margin:.65rem 0}a{color:#075e61;overflow-wrap:anywhere}
a:focus-visible{outline:.2rem solid #c6651f;outline-offset:3px}nav{display:flex;gap:.5rem 1.15rem;flex-wrap:wrap;padding:.6rem 0;border-block:1px solid #a9bdbd}
.by{color:#4d6569}.intro{font-size:1.13rem}.source-links{font-size:.9rem}.skip{position:absolute;left:-200vw}.skip:focus{position:relative;left:.5rem}
table{border-collapse:collapse;width:100%;margin:1rem 0}td,th{text-align:left;padding:.4rem;vertical-align:top;border-bottom:1px solid #c7d2d3}
code{overflow-wrap:anywhere}li>h3{margin-bottom:.25rem}caption{text-align:left;font-weight:600}dt{font-weight:bold}dd{margin:0 0 .7rem}h2,h3,caption{break-after:avoid}tr{break-inside:avoid}
@page{size:Letter;margin:.65in .8in}@media print{:root{font:10.5pt/1.4 Arial,sans-serif}main{max-width:none;padding:0}h1{font-size:23pt}h2{font-size:16pt;margin:14pt 0 4pt}h3{font-size:12pt}nav,.skip{display:none}a{color:#164b53}.intro{font-size:11.5pt}p{orphans:3;widows:3}}
"""

def link(label,url):
    return f'<a href="{escape(url,quote=True)}">{escape(label)}</a>'


def sections(text):
    return [" ".join(block.splitlines()).strip() for block in re.split(r"\n\s*\n", text.strip()) if block.strip()]


def page(title,content):
    return ('<!doctype html><html lang="en-US"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="author" content="Robert Thomas King"><title>'+escape(title)+'</title><style>'+CSS+
            '</style></head><body><a class="skip" href="#reading">Skip to the reading</a><main id="reading">'+content+'</main></body></html>\n')


def working_calculation(inputs, totals):
    direct, attributed, total = totals
    liters = inputs["electricity"] * inputs["grid_intensity"]
    return (
        '<section aria-labelledby="calculation"><h2 id="calculation">Reproduce the 2023 U.S. estimate</h2>'
        '<p>Berkeley Lab’s December 2024 report supplies three inputs. The gallon conversion is exact. '
        'The inputs are modeled or rounded, so the results are approximate.</p>'
        '<ol><li><h3>Water consumed at facilities</h3>'
        + f'<p>{inputs["direct"]} billion liters ÷ {L_PER_US_GAL} liters per US gallon ≈ '
          f'<strong>{direct:.2f} billion US gallons</strong>. '
        + link('Direct water, report p. 55', PRIMARY+'#page=55') + '</p></li>'
        '<li><h3>Water attributed to electricity generation</h3>'
        + f'<p>{inputs["electricity"]} TWh equals {inputs["electricity"]} billion kWh. '
          f'Multiply by the report’s factor for electricity used by U.S. data centers, {inputs["grid_intensity"]} liters per kWh, '
          f'to get {liters} billion liters. Divide by {L_PER_US_GAL} liters per US gallon '
          f'to get approximately <strong>{attributed:.2f} billion US gallons</strong>. '
        + link('Electricity, report p. 52', PRIMARY+'#page=52') + ' · '
        + link('Grid factor, report p. 57', PRIMARY+'#page=57') + '</p></li>'
        '<li><h3>Combine both components</h3>'
        + f'<p>({inputs["direct"]} + {liters}) billion liters ÷ {L_PER_US_GAL} liters per US gallon '
          f'≈ <strong>{total:.2f} billion US gallons</strong> for U.S. data centers in 2023. '
          'Round after adding the components. The electricity share is a national attribution. '
          'For a local permit, identify the facility’s water sources, seasonal demand and electricity supply.</p></li></ol>'
        '<h3>Check the numbers yourself</h3><p>From the root of the '
        + link('public repository', 'https://github.com/Kinrokin/data-center-water-audit')
        + ', run <code>python analysis/reproduce_calculations.py</code> with Python 3. '
          'The command reads the source inputs and compares all nine published rows against independently calculated amounts, units and scope.</p>'
        + '<p>'+link('Source input CSV','../data/national_inputs.csv')+' · '
        + link('Published results CSV','../data/derived_metrics.csv')+' · '
        + link('Python checker','../analysis/reproduce_calculations.py')+' · '
        + link('US gallon definition, source 23','#source-23')+'</p></section>'
    )


def build_html(root):
    rows = json.loads((root/"evidence/SOURCE_REGISTER.json").read_text(encoding="utf-8"))
    refs = {x["id"]:x for x in rows}
    inputs = source_inputs(root)
    totals = calculate(inputs)
    direct, attributed, total = totals
    parts = sections((root/ARTICLE).read_text(encoding="utf-8"))
    article = [f'<h1>{escape(parts[0])}</h1><p class="by">{escape(parts[1])}</p>',
        '<nav aria-label="Reading options">'+link('Read the essay','#essay')+link('See the calculation step by step',SOURCE_HTML+'#calculation')+link('Article PDF',ARTICLE_PDF)+link('Evidence and sources',SOURCE_HTML)+link('Evidence PDF',SOURCE_PDF)+'</nav>',
        f'<p class="intro">The 2023 U.S. reconstruction gives about <strong>{direct:.2f} billion US gallons</strong> consumed at facilities and <strong>{attributed:.2f} billion US gallons</strong> attributed to electricity generation. Together they give <strong>{total:.2f} billion US gallons</strong>.</p>',
        '<p>'+link('Electricity use, p. 52',PRIMARY+'#page=52')+' · '+link('Direct water, p. 55',PRIMARY+'#page=55')+' · '+link('Grid attribution, p. 57',PRIMARY+'#page=57')+'</p>',
        '<p>Grid-level attribution describes an average. A town needs its permit or service agreement and seasonal utility capacity to assess its own proposal. '+link('Download the nine published rows (CSV)', 'data/derived_metrics.csv')+' · '+link('Check a facility observation',SOURCE_HTML+'#local-observations')+' · '+link('Read the December source note',SOURCE_HTML+'#edition-note')+'</p>',
        '<article id="essay">']
    cite=[]
    def citations(ids):
        return '<p class="source-links">Sources · '+' · '.join(link(str(i)+'. '+refs[i]['title'],refs[i]['url']) for i in ids)+'</p>'
    for block in parts[2:]:
        if block in ARTICLE_CITES:
            if cite:article.append(citations(cite))
            cite=ARTICLE_CITES[block]
            article.append('<h2>'+escape(block)+'</h2>')
        else:article.append('<p>'+escape(block)+'</p>')
    if cite:article.append(citations(cite))
    article.append('</article>')
    notes=sections((root/SOURCES).read_text(encoding="utf-8"))
    evidence=['<h1>'+escape(notes[0])+'</h1>','<p class="by">'+escape(notes[1])+'</p>',
        '<nav aria-label="Evidence options">'+link('Read the essay','../index.html')+link('See the calculation','#calculation')+link('Download evidence PDF','Sources_and_Calculations.pdf')+link('Source readings and page links','../data/national_inputs.csv')+link('Metric table','../data/derived_metrics.csv')+'</nav>']
    evidence.append(working_calculation(inputs, totals))
    evidence.append(
        '<section><h2 id="local-observations">Can the utility serve a dry August day?</h2>'
        '<p>An annual consumption total and a contract for peak daily delivery answer different questions. '
        'Ask for the seasonal firm-capacity study, existing commitments and the conditions at the connection. '
        'The fictional example leaves this capacity unknown.</p>'
        '<p>Check a facility CSV from the repository root with '
        '<code>python analysis/reproduce_calculations.py --observations path/to/observations.csv</code>. '
        'The verifier reports the national calculation and the local observation check separately. '
        'Read the cited meter report, contract or utility study to confirm each submitted value.</p>'
        '<p>'+link('Fictional facility observations (CSV)', '../data/facility_observations.example.csv')+' · '
        +link('Facility field dictionary (CSV)', '../data/facility_audit_schema.csv')+' · '
        +link('Units, statuses and recording guidance', 'https://github.com/Kinrokin/data-center-water-audit/blob/main/data/LOCAL_OBSERVATIONS.md')
        +'</p></section>'
    )
    for block in notes[2:]:
        if block.startswith("December reader note"):
            evidence.append('<h2 id="edition-note">'+escape(block)+'</h2>')
        elif re.match(r"^\d+\. ",block):
            num=int(block.partition('.')[0]);evidence.append('<h3 id="source-'+str(num)+'">'+escape(block)+'</h3>')
        elif block.startswith("https://"):
            evidence.append('<p>'+link('Open primary source',block)+'</p>')
        elif len(block)<80 and not block.endswith(('.',')')):
            evidence.append('<h2>'+escape(block)+'</h2>')
        else:evidence.append('<p>'+escape(block)+'</p>')
        if block.startswith('The model describes U.S.'):
            evidence.append('<p>'+link('Report p. 52',PRIMARY+'#page=52')+' · '+link('Report p. 55',PRIMARY+'#page=55')+' · '+link('Report p. 57',PRIMARY+'#page=57')+'</p>')
    return {"index.html":page(parts[0],''.join(article)),SOURCE_HTML:page(notes[0],''.join(evidence))}


def make_docx(root):
    from docx import Document
    from docx.shared import Pt
    doc=Document();doc.core_properties.author="Robert Thomas King"
    parts=sections((root/ARTICLE).read_text(encoding="utf-8"));doc.core_properties.title=parts[0]
    doc.styles['Normal'].font.name='Georgia';doc.styles['Normal'].font.size=Pt(11)
    doc.add_heading(parts[0],0);doc.add_paragraph(parts[1],"Subtitle")
    for block in parts[2:]:
        if block in ARTICLE_CITES:doc.add_heading(block,1)
        else:doc.add_paragraph(block)
    doc.save(root/DOCX)


def make_pdfs(root, browser):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as api:
        br=api.chromium.launch(executable_path=browser)
        try:
            for html,filename in [('index.html',ARTICLE_PDF),(SOURCE_HTML,SOURCE_PDF)]:
                tab=br.new_page(java_script_enabled=False)
                # Give printed relative URLs a public resolution without dependency on a running server.
                text=(root/html).read_text(encoding="utf-8").replace('<head>','<head><base href="'+SITE+html+'">',1)
                tab.set_content(text)
                tab.pdf(path=str(root/filename),tagged=True,outline=True,prefer_css_page_size=True)
                tab.close()
        finally:br.close()


def manifest(root):
    return ''.join(hashlib.sha256((root/name).read_bytes()).hexdigest()+'  '+name+'\n' for name in RELEASE)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true',help="Verify the committed edition without writing it.")
    p.add_argument('--chromium',help="Optional path to a local Chromium executable for PDF production.")
    args=p.parse_args()
    audit=verify(ROOT)
    pages=build_html(ROOT)
    text={**pages,"analysis/reproduction_output.txt":audit}
    if args.check:
        for path,expected in text.items():
            if (ROOT/path).read_text(encoding="utf-8")!=expected: raise SystemExit("Rebuild stale reading artifact: "+path)
        if (ROOT/'RELEASE_SHA256.txt').read_text(encoding="utf-8")!=manifest(ROOT):raise SystemExit("Release inventory or content digest differs")
    else:
        for path,body in text.items():(ROOT/path).write_bytes(body.encode('utf-8'))
        make_docx(ROOT);make_pdfs(ROOT,args.chromium)
        (ROOT/'RELEASE_SHA256.txt').write_bytes(manifest(ROOT).encode('utf-8'))
    print(audit,end="");print("Verified edition inventory:", len(RELEASE), "artifacts")


if __name__ == "__main__":
    main()
