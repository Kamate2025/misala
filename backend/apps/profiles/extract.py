"""Local bounded reader. The worker passes bytes on stdin and suppresses parser diagnostics."""
import io
import json
import re
import resource
import sys
import zipfile

from defusedxml import ElementTree
from pypdf import PdfReader

LIMIT = 8 * 1024 * 1024
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def check_container(data, kind):
    if kind == "pdf":
        return data.startswith(b"%PDF-") and b"%%EOF" in data[-4096:]
    if kind != "docx" or not zipfile.is_zipfile(io.BytesIO(data)):
        return False
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        parts = archive.infolist()
        if len(parts) > 1500 or sum(p.file_size for p in parts) > 32 * 1024 * 1024:
            return False
        manifest = archive.getinfo("[Content_Types].xml")
        if manifest.file_size > 65536 or archive.getinfo("word/document.xml").file_size > 8 * 1024 * 1024:
            return False
        root = ElementTree.fromstring(archive.read(manifest))
        return any(p.get("PartName") == "/word/document.xml" and p.get("ContentType") == DOCX_TYPE for p in root)


def blocks(data, kind):
    if kind == "pdf":
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise ValueError()
        for i, page in enumerate(reader.pages):
            if i >= 50:
                break
            yield f"Page {i + 1}", page.extract_text() or ""
    else:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            root = ElementTree.fromstring(archive.read("word/document.xml"))
        if root.tag != W + "document":
            raise ValueError()
        for i, paragraph in enumerate(root.iter(W + "p")):
            yield f"Paragraph {i + 1}", "".join(n.text or "" for n in paragraph.iter(W + "t"))


HEADINGS = {
    "country of residence": "country", "country": "country", "skills": "skills",
    "technical skills": "skills", "interests": "interests", "languages": "languages",
    "education": "education", "qualifications": "education", "work experience": "experience",
    "professional experience": "experience", "experience": "experience",
    "summary": "summary", "profile": "summary", "professional summary": "summary",
    "full name": "full_name", "name": "full_name",
    "professional headline": "headline", "headline": "headline",
    "location": "location", "city": "location",
    "career interests": "career_interests", "career objective": "career_interests",
    "certifications": "certifications", "certificates": "certifications",
    "training": "training", "courses": "training",
    "projects": "projects", "volunteering": "volunteering",
    "volunteer experience": "volunteering", "achievements": "achievements",
}

ENTRY_SECTIONS = {"education", "experience", "certifications", "training", "projects", "volunteering"}


def extract(data, kind):
    fields, locations, fallback = {}, {}, []
    section = None
    length = 0
    for locator, block in blocks(data, kind):
        for line in block.splitlines():
            line = " ".join(line.replace("\x00", "").split()).strip(" •\t")
            if not line:
                continue
            length += len(line)
            if len(fallback) < 12:
                fallback.append((locator, line[:240]))
            label, sep, value = line.partition(":")
            if label.lower() in HEADINGS:
                section = HEADINGS[label.lower()]
                line = value.strip() if sep else ""
            if not section or not line:
                continue
            refs = locations.setdefault(section, [])
            if locator not in refs and len(refs) < 50:
                refs.append(locator)
            if section in ("country", "location", "full_name", "headline"):
                fields[section] = line[:100]
                section = None
            elif section == "summary":
                fields[section] = (fields.get(section, "") + " " + line).strip()[:4000]
            elif section in ENTRY_SECTIONS:
                items = fields.setdefault(section, [])
                if len(items) < 40:
                    item = {
                        "title": line[:240], "organization": "", "dates": "",
                        "details": line[240:2240], "start_date": "", "end_date": "",
                    }
                    if section == "education":
                        item.update({"field_of_study": "", "level": "", "achievements": []})
                        lower = line.lower()
                        for keyword, level in (
                            ("doctorate", "doctorate"), ("ph.d", "doctorate"),
                            ("master", "masters"), ("bachelor", "bachelors"),
                            ("diploma", "diploma"), ("certificate", "certificate"),
                        ):
                            if keyword in lower:
                                item["level"] = level
                                break
                    if section == "experience":
                        item.update({"employment_type": "", "years": None})
                        years = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\b", line, re.I)
                        if years and "experience" in line.lower():
                            item["years"] = float(years.group(1))
                    items.append(item)
            else:
                items = fields.setdefault(section, [])
                for term in re.split(r"[,;•|]", line):
                    term = term.strip()[:160]
                    if term and term not in items and len(items) < 80:
                        items.append(term)
        if length > 100000:
            break
    if length < 24:
        raise ValueError()
    if not fields:
        fields["summary"] = "\n".join(line for _, line in fallback)
        locations["summary"] = list(dict.fromkeys(loc for loc, _ in fallback))
    return {"fields": fields, "locators": locations}


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    try:
        content = sys.stdin.buffer.read(LIMIT + 1)
        kind = sys.argv[1]
        if len(content) > LIMIT or not check_container(content, kind):
            raise ValueError()
        print(json.dumps(extract(content, kind)))
    except Exception:
        print(json.dumps({"error": "unreadable_document"}))
        sys.exit(1)
