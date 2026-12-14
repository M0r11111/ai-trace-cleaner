"""Тесты скрипта: python -m unittest discover tests"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ai-trace-cleaner", "scripts"))
import clean_text as ct  # noqa: E402

ZW = "​"
CORE = ('<?xml version="1.0"?><cp:coreProperties xmlns:cp="c" xmlns:dc="d">'
        "<dc:creator>Иван Петров</dc:creator><cp:lastModifiedBy>Иван</cp:lastModifiedBy>"
        "</cp:coreProperties>")
APP = '<?xml version="1.0"?><Properties><Application>python-docx</Application></Properties>'
RELS = ('<?xml version="1.0"?><Relationships><Relationship Id="r1" '
        'Target="https://example.com/page?utm_source=chatgpt.com&amp;id=5" TargetMode="External"/>'
        "</Relationships>")


def make_zip(path, parts, first=None):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        if first:
            z.writestr(zipfile.ZipInfo(first[0]), first[1])  # stored, как mimetype в ODF
        for name, data in parts.items():
            z.writestr(name, data)


def read(path, name):
    with zipfile.ZipFile(path) as z:
        return z.read(name).decode("utf-8")


def slurp(path, mode="rb"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8", "newline": ""})) as f:
        return f.read()


def spit(path, data):
    with open(path, "wb") as f:
        f.write(data)


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = ct.main(list(argv))
    return code, buf.getvalue()


class CleanString(unittest.TestCase):
    def test_invisible_and_spaces(self):
        out, rep = ct.clean(f"при{ZW}вет мир﻿\U000e0041")
        self.assertEqual(out, "привет мир")
        self.assertTrue(rep.dirty)

    def test_nbsp_kept(self):
        out, rep = ct.clean("10 000 ₸")
        self.assertEqual(out, "10 000 ₸")
        self.assertFalse(rep.dirty)

    def test_chatgpt_artifacts(self):
        src = "Факт :contentReference[oaicite:3]{index=3}. Ещё 【4†source】 и citeturn0search1."
        out, _ = ct.clean(src)
        self.assertEqual(out, "Факт. Ещё и.")

    def test_utm(self):
        cases = {
            "https://a.kz/x?utm_source=chatgpt.com": "https://a.kz/x",
            "https://a.kz/x?utm_source=chatgpt.com&id=1": "https://a.kz/x?id=1",
            "https://a.kz/x?id=1&utm_source=claude.ai": "https://a.kz/x?id=1",
            "(см. https://a.kz/?utm_source=perplexity)": "(см. https://a.kz/)",
        }
        for src, want in cases.items():
            self.assertEqual(ct.clean(src)[0], want)

    def test_question_marks_survive(self):
        src = "Как дела? Ссылка https://a.kz/?utm_source=chatgpt.com и всё?"
        self.assertEqual(ct.clean(src)[0], "Как дела? Ссылка https://a.kz/ и всё?")

    def test_homoglyphs(self):
        word = "пpивeт"  # латинские p и e
        out, rep = ct.clean(word)
        self.assertEqual(out, word)
        self.assertTrue(rep.found)
        out, _ = ct.clean(word, fix_homoglyphs=True)
        self.assertEqual(out, "привет")

    def test_emoji_variation_selector_kept(self):
        self.assertEqual(ct.clean("❤️")[0], "❤️")

    def test_style_report(self):
        text = "Важно отметить, что это играет ключевую роль. I hope this helps! — и — и —"
        joined = " ".join(ct.style_report(text))
        self.assertIn("важно отметить", joined)
        self.assertIn("i hope this helps", joined)


class OfficeFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def p(self, name):
        return os.path.join(self.d, name)

    def test_docx(self):
        doc = ('<?xml version="1.0"?><w:document><w:body><w:p><w:r><w:t>Отчёт&#x200B; готов'
               "</w:t></w:r></w:p><w:p><w:r><w:t xml:space=\"preserve\">Важно отметить [oaicite:1]"
               "</w:t></w:r></w:p></w:body></w:document>")
        make_zip(self.p("a.docx"), {"word/document.xml": doc, "docProps/core.xml": CORE,
                                    "docProps/app.xml": APP, "word/_rels/document.xml.rels": RELS})
        code, out = run(self.p("a.docx"), "--strip-meta")
        self.assertEqual(code, 0)
        res = self.p("a_clean.docx")
        body = read(res, "word/document.xml")
        self.assertIn("Отчёт готов", body)
        self.assertNotIn("oaicite", body)
        self.assertNotIn("Иван", read(res, "docProps/core.xml"))
        self.assertIn('Target="https://example.com/page?id=5"', read(res, "word/_rels/document.xml.rels"))
        self.assertIn("python-docx", out)
        self.assertIn("важно отметить", out)

    def test_xlsx(self):
        ss = ('<?xml version="1.0"?><sst><si><t>Выручка' + ZW + "</t></si>"
              "<si><r><t>Ссылка https://x.kz?utm_source=chatgpt.com</t></r></si></sst>")
        sheet = '<?xml version="1.0"?><worksheet><sheetData><row><c t="inlineStr"><is><t>ok </t></is></c></row></sheetData></worksheet>'
        make_zip(self.p("b.xlsx"), {"xl/sharedStrings.xml": ss, "xl/worksheets/sheet1.xml": sheet,
                                    "xl/comments1.xml": "<comments><t>прим" + ZW + "</t></comments>"})
        run(self.p("b.xlsx"))
        res = self.p("b_clean.xlsx")
        self.assertIn("<t>Выручка</t>", read(res, "xl/sharedStrings.xml"))
        self.assertIn("https://x.kz<", read(res, "xl/sharedStrings.xml"))
        self.assertIn("<t>ok </t>", read(res, "xl/worksheets/sheet1.xml"))
        self.assertNotIn(ZW, read(res, "xl/comments1.xml"))

    def test_pptx(self):
        slide = '<?xml version="1.0"?><p:sld><a:p><a:r><a:t>Слайд' + ZW + "&#8203; 1</a:t></a:r></a:p></p:sld>"
        notes = '<?xml version="1.0"?><p:notes><a:t>Надеюсь, это поможет' + ZW + "</a:t></p:notes>"
        make_zip(self.p("c.pptx"), {"ppt/slides/slide1.xml": slide,
                                    "ppt/notesSlides/notesSlide1.xml": notes,
                                    "ppt/slides/_rels/slide1.xml.rels": RELS,
                                    "docProps/core.xml": CORE.replace("Иван Петров", "PptxGenJS")
                                    .replace("<cp:lastModifiedBy>", "<dc:subject>PptxGenJS Presentation"
                                             "</dc:subject><cp:lastModifiedBy>")})
        self.assertEqual(run(self.p("c.pptx"), "--check")[0], 1)
        code, out = run(self.p("c.pptx"), "--strip-meta")
        res = self.p("c_clean.pptx")
        self.assertIn("след генератора", out)
        self.assertNotIn("PptxGenJS", read(res, "docProps/core.xml"))
        self.assertIn("<a:t>Слайд 1</a:t>", read(res, "ppt/slides/slide1.xml"))
        self.assertNotIn(ZW, read(res, "ppt/notesSlides/notesSlide1.xml"))
        self.assertIn("надеюсь, это поможет", out)

    def test_odt_mimetype_first_and_stored(self):
        make_zip(self.p("d.odt"), {"content.xml": "<office:text><text:p>Текст" + ZW + "</text:p></office:text>",
                                   "meta.xml": "<meta><meta:generator>SuperAI Writer</meta:generator></meta>"},
                 first=("mimetype", "application/vnd.oasis.opendocument.text"))
        _, out = run(self.p("d.odt"))
        with zipfile.ZipFile(self.p("d_clean.odt")) as z:
            first = z.infolist()[0]
            self.assertEqual(first.filename, "mimetype")
            self.assertEqual(first.compress_type, zipfile.ZIP_STORED)
            self.assertIn("<text:p>Текст</text:p>", z.read("content.xml").decode())
        self.assertIn("SuperAI Writer", out)

    def test_original_untouched(self):
        make_zip(self.p("e.docx"), {"word/document.xml": "<w:t>a" + ZW + "</w:t>"})
        before = slurp(self.p("e.docx"))
        run(self.p("e.docx"))
        self.assertEqual(before, slurp(self.p("e.docx")))


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = os.path.join(self.d, name)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return path

    def test_check_exit_codes(self):
        clean_file = self.write("ok.md", "Обычный текст.\r\n")
        dirty_file = self.write("bad.md", "Текст" + ZW + "\n")
        self.assertEqual(run(clean_file, "--check")[0], 0)
        self.assertEqual(run(dirty_file, "--check")[0], 1)
        self.assertFalse(os.path.exists(os.path.join(self.d, "bad_clean.md")))

    def test_in_place_keeps_line_endings(self):
        path = self.write("x.md", "a" + ZW + "\r\nb\r\n")
        self.assertEqual(run(path, "--in-place")[0], 1)
        self.assertEqual(slurp(path, "r"), "a\r\nb\r\n")
        self.assertEqual(run(path, "--in-place")[0], 0)

    def test_folder(self):
        self.write("one.txt", "x" + ZW)
        os.mkdir(os.path.join(self.d, "sub"))
        self.write(os.path.join("sub", "two.md"), "y" + ZW)
        _, out = run(self.d, "--report-only")
        self.assertIn("one.txt", out)
        self.assertIn("two.md", out)

    def test_json(self):
        import json
        path = self.write("j.txt", "a" + ZW)
        _, out = run(path, "--json", "--report-only")
        data = json.loads(out)
        self.assertEqual(data[0]["file"], path)
        self.assertTrue(data[0]["fixed"])

    def test_pdf_explained(self):
        path = os.path.join(self.d, "f.pdf")
        spit(path, b"%PDF")
        _, out = run(path)
        self.assertIn("не поддерживается", out)


if __name__ == "__main__":
    unittest.main()
