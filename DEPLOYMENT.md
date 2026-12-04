# Publishing and checking this edition

The static reading site serves the root of this public repository. The article and evidence contain their complete text and links in HTML. Each PDF also has headings, tagged text and links to primary references. README and PDF links work independently of the Pages site.

Run `python tools/build_publication.py --check` before packaging. It is a read-only check of the committed edition. To verify structural tags, section text, links, unit substitutions, changed published numbers and the local measurement example:

```sh
python -m pip install python-docx==1.2.0 pypdf==6.2.0
python -m unittest discover -s tests -v
```

To rebuild after an intentional editorial change, install Playwright, run `python -m playwright install chromium`, then run `python tools/build_publication.py`. A local Chromium installation can be selected with `--chromium /path/to/chromium`. The builder reads the original article and evidence notes, writes the two HTML editions, the article's DOCX, both PDFs, the calculation receipt and their release inventory. Record all changes in one revision and rerun the checks. Browser-generated PDF bytes can differ across Chromium versions and timestamps; the committed inventory identifies the delivered edition.

Every pull request and push to main runs the verification workflow, including changes to data-only files. Branch-based Pages publishing serves the merged root. Original package manifests describe their historical editions.
