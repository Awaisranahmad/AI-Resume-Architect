# app.py - Resume Builder (Streamlit)
#
# Fill in your details on the left, the preview updates live, and the
# DOCX download contains every section the preview shows.

import html
import io
import re

import streamlit as st
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

# Page config pehle daalo
st.set_page_config(page_title="Resume Builder", layout="wide")

st.title("📄 Simple Resume Builder")
st.markdown("Fill in your details on the left — the preview updates live, "
            "and the DOCX download contains every section you see here.")

# Sidebar for info
with st.sidebar:
    st.header("Status")
    st.info("No API calls in this version → no crash")
    st.write("Streamlit version check:", st.__version__)


# --- Helpers (pure functions, covered by tests/test_app.py) ----------------

def esc(text):
    """Escape user text before it goes into st.markdown.

    st.markdown renders raw HTML, so a name like
    ``<img src=x onerror=...>`` would otherwise land in the page as live
    markup. Escaping keeps it visible as plain text.
    """
    return html.escape(text or "")


def safe_filename(name):
    """Build a safe download filename from the user's name.

    Strips characters that are illegal in filenames (``/ \\ : * ? " < > |``)
    so a name can never break the download path; falls back to "Resume".
    """
    base = re.sub(r"[^A-Za-z0-9 _.\-]+", "", (name or "").strip())
    base = re.sub(r"\s+", "_", base).strip("._") or "Resume"
    return f"{base}_Resume.docx"


# Order of sections, shared by the preview and the DOCX export so the
# download can never silently drop a section the preview shows.
RESUME_SECTIONS = ("ABOUT ME", "EDUCATION", "EXPERIENCE", "SKILLS")


def create_simple_docx(name, job, phone, email, location,
                       summary, education, experience, skills):
    """Build the resume DOCX. Every section the preview shows is included.

    Takes the field values as arguments (instead of reading globals) so
    the export is testable without running Streamlit.
    """
    doc = Document()

    heading = doc.add_paragraph()
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = heading.add_run((name or "RESUME").upper())
    run.font.size = Pt(24)
    run.bold = True

    for line in (job, f"{phone} | {email} | {location}"):
        p = doc.add_paragraph(line or "")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    bodies = {
        "ABOUT ME": summary,
        "EDUCATION": education,
        "EXPERIENCE": experience,
        "SKILLS": skills,
    }
    for title in RESUME_SECTIONS:
        doc.add_heading(title, level=1)
        doc.add_paragraph(bodies[title] or "")

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


# Main inputs
col1, col2 = st.columns([1, 1.5])

with col1:
    st.subheader("Your Details")
    name = st.text_input("Full Name", "Awais Khan")
    job = st.text_input("Job Title", "AI Enthusiast / Developer")
    email = st.text_input("Email", "awais@example.com")
    phone = st.text_input("Phone", "+92-300-1234567")
    location = st.text_input("Location", "Islamabad, Pakistan")

    summary = st.text_area("About Me", "Passionate about building tools...", height=120)
    education = st.text_area("Education", "BS Computer Science - Some University, 2020-2024", height=100)
    experience = st.text_area("Experience", "Freelance AI projects...", height=150)
    skills = st.text_area("Skills", "Python, Streamlit, Groq, HuggingFace", height=100)

with col2:
    st.subheader("Resume Preview")
    st.markdown(f"## {esc(name.upper())}")
    st.markdown(f"**{esc(job)}**")
    st.markdown(f"{esc(phone)} | {esc(email)} | {esc(location)}")

    st.markdown("### ABOUT ME")
    st.write(esc(summary))

    st.markdown("### EDUCATION")
    st.write(esc(education))

    st.markdown("### EXPERIENCE")
    st.write(esc(experience))

    st.markdown("### SKILLS")
    st.write(esc(skills))

if st.button("Download DOCX"):
    docx_file = create_simple_docx(
        name, job, phone, email, location,
        summary, education, experience, skills,
    )
    st.download_button(
        label="📥 Download Resume.docx",
        data=docx_file,
        file_name=safe_filename(name),
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
st.markdown("---")
st.caption("Agar yeh page poori dikhi (title, inputs, preview) to bata – ab hum Groq/HF wapis add karenge step by step.")
