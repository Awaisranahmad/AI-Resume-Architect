"""Tests for app.py — run with:  python3 -m unittest discover -s tests -v

No API key, no network, no Streamlit install needed: the ``streamlit``
module is stubbed (it records every markdown/write call so the tests can
prove user input never reaches the page unescaped), while the DOCX export
is exercised with the real python-docx.
"""

import importlib.util
import io
import os
import sys
import unittest
import zipfile

from docx import Document

HERE = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(HERE)


class _Ctx:
    """Stand-in for ``st.sidebar`` / ``st.columns`` blocks."""

    def __enter__(self):
        return None

    def __exit__(self, *exc):
        return False


class _StreamlitStub:
    """Minimal Streamlit stand-in that records rendered text."""

    def __init__(self, inputs=None):
        self.inputs = inputs or {}
        self.markdown_calls = []
        self.write_calls = []
        self.__version__ = "1.42.0"
        self.sidebar = _Ctx()

    def set_page_config(self, *args, **kwargs):
        pass

    def title(self, *args, **kwargs):
        pass

    def header(self, *args, **kwargs):
        pass

    def info(self, *args, **kwargs):
        pass

    def subheader(self, *args, **kwargs):
        pass

    def caption(self, *args, **kwargs):
        pass

    def markdown(self, text, *args, **kwargs):
        self.markdown_calls.append(text)

    def write(self, *args, **kwargs):
        self.write_calls.append(" ".join(str(a) for a in args))

    def columns(self, spec, *args, **kwargs):
        return (_Ctx(), _Ctx())

    def text_input(self, label, value="", *args, **kwargs):
        return self.inputs.get(label, value)

    def text_area(self, label, value="", *args, **kwargs):
        return self.inputs.get(label, value)

    def button(self, *args, **kwargs):
        return False

    def download_button(self, *args, **kwargs):
        return False


def load_app(inputs=None):
    """Import a fresh copy of app.py with Streamlit stubbed."""
    stub = _StreamlitStub(inputs)
    sys.modules["streamlit"] = stub
    # Drop any previous import so each test gets a clean module run.
    sys.modules.pop("app", None)
    spec = importlib.util.spec_from_file_location(
        "app", os.path.join(APP_DIR, "app.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, stub


HOSTILE = {
    "Full Name": "<img src=x onerror=alert(1)>",
    "Job Title": "Dev <script>alert(2)</script>",
    "Email": "a@b.com",
    "Phone": "+92-300-1234567",
    "Location": "Multan <b>bold</b>",
    "About Me": "Hi <iframe src=evil>",
    "Education": "BS <svg onload=alert(3)>",
    "Experience": "Worked <a href=javascript:alert(4)>here</a>",
    "Skills": "Python, <style>*{}</style>",
}


def docx_paragraph_texts(buf):
    """Paragraph texts of a DOCX held in a BytesIO."""
    buf.seek(0)
    doc = Document(buf)
    return [p.text for p in doc.paragraphs]


class TestEscaping(unittest.TestCase):
    def test_esc_neutralises_markup(self):
        app, _ = load_app()
        self.assertEqual(app.esc("<img src=x onerror=alert(1)>"),
                         "&lt;img src=x onerror=alert(1)&gt;")
        self.assertEqual(app.esc("a & b"), "a &amp; b")
        self.assertEqual(app.esc("plain text"), "plain text")
        self.assertEqual(app.esc(""), "")
        self.assertEqual(app.esc(None), "")

    def test_preview_never_renders_raw_user_markup(self):
        _, stub = load_app(HOSTILE)
        rendered = stub.markdown_calls + stub.write_calls
        self.assertTrue(rendered, "expected the preview to render text")
        for bad in ("<img", "<script", "<svg", "<iframe", "<style",
                    "<a href", "<b>"):
            for call in rendered:
                self.assertNotIn(bad, call,
                                 f"raw {bad} reached the page: {call!r}")
        # ...but the text itself is still shown, just escaped. (The name is
        # uppercased by the preview, so its escaped form is uppercase too.)
        joined = " ".join(rendered)
        self.assertIn("&lt;IMG SRC=X ONERROR=ALERT(1)&gt;", joined)
        self.assertIn("&lt;script&gt;", joined)


class TestSafeFilename(unittest.TestCase):
    def test_strips_illegal_characters(self):
        app, _ = load_app()
        self.assertEqual(app.safe_filename("Awais/Rana: CV"),
                         "AwaisRana_CV_Resume.docx")
        self.assertEqual(app.safe_filename('a*b?c"d<e>f|g\\h'),
                         "abcdefgh_Resume.docx")

    def test_spaces_become_underscores(self):
        app, _ = load_app()
        self.assertEqual(app.safe_filename("Rana Awais Ahmad"),
                         "Rana_Awais_Ahmad_Resume.docx")

    def test_empty_name_falls_back(self):
        app, _ = load_app()
        self.assertEqual(app.safe_filename(""), "Resume_Resume.docx")
        self.assertEqual(app.safe_filename("   "), "Resume_Resume.docx")
        self.assertEqual(app.safe_filename("///"), "Resume_Resume.docx")


class TestDocxExport(unittest.TestCase):
    def test_all_four_sections_present_in_order(self):
        app, _ = load_app()
        buf = app.create_simple_docx(
            "Awais Khan", "Flutter Developer", "+92-300-1234567",
            "awais@example.com", "Multan, Pakistan",
            "Passionate about building tools.",
            "BS IT - UoE Lahore, 2022-2026",
            "Freelance Flutter projects.",
            "Python, Flutter, Dart",
        )
        texts = docx_paragraph_texts(buf)
        for heading in ("ABOUT ME", "EDUCATION", "EXPERIENCE", "SKILLS"):
            self.assertIn(heading, texts)
        positions = [texts.index(h) for h in
                     ("ABOUT ME", "EDUCATION", "EXPERIENCE", "SKILLS")]
        self.assertEqual(positions, sorted(positions),
                         "sections out of order")
        for body in ("Passionate about building tools.",
                     "BS IT - UoE Lahore, 2022-2026",
                     "Freelance Flutter projects.",
                     "Python, Flutter, Dart"):
            self.assertIn(body, texts)
        self.assertIn("AWAIS KHAN", texts)
        self.assertIn("Flutter Developer", texts)
        self.assertIn("+92-300-1234567 | awais@example.com | Multan, Pakistan",
                      texts)

    def test_empty_name_does_not_crash(self):
        # Old code did p.runs[0] on an empty-name paragraph -> IndexError.
        app, _ = load_app()
        buf = app.create_simple_docx(
            "", "", "", "", "", "", "", "", "")
        texts = docx_paragraph_texts(buf)
        self.assertIn("RESUME", texts)

    def test_output_is_a_valid_docx(self):
        app, _ = load_app()
        buf = app.create_simple_docx(
            "Test", "Job", "1", "e@x.com", "Lahore",
            "s", "e", "x", "k")
        buf.seek(0)
        self.assertTrue(zipfile.is_zipfile(buf),
                        "DOCX output is not a valid zip/docx file")
        buf.seek(0)
        names = zipfile.ZipFile(buf).namelist()
        self.assertIn("word/document.xml", names)

    def test_resume_sections_constant_matches_export(self):
        app, _ = load_app()
        self.assertEqual(app.RESUME_SECTIONS,
                         ("ABOUT ME", "EDUCATION", "EXPERIENCE", "SKILLS"))


if __name__ == "__main__":
    unittest.main()
