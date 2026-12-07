import io
from pathlib import Path

from google.genai import types

import config
from src.llm_clients import _gemini

IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg",
               ".jpeg": "image/jpeg", ".webp": "image/webp"}
TEXT_TYPES = {".txt", ".md", ".json", ".log"}
MAX_PDF_PAGES = 40
MAX_ROWS = 200
PPTX_READ_IMAGES = True      # read text inside pictures on slides (uses the vision model)
MAX_PPTX_IMAGES = 15         # cap vision calls per deck
MIN_IMAGE_BYTES = 5000       # skip tiny icons/logos


MAX_OCR_PAGES = 5  # scanned pages read by the vision model per file (uses Gemini quota)


def read_pdf_basic(data):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    return "\n\n".join((p.extract_text() or "") for p in reader.pages[:MAX_PDF_PAGES])


def read_pdf(data):
    try:
        import pymupdf
    except ImportError:
        return read_pdf_basic(data)  # PyMuPDF not installed: use the old reader
    doc = pymupdf.open(stream=data, filetype="pdf")
    parts, ocr_used = [], 0
    for i, page in enumerate(doc):
        if i >= MAX_PDF_PAGES:
            break
        text = page.get_text().strip()
        if len(text) < 20 and ocr_used < MAX_OCR_PAGES:  # probably a scanned page
            pix = page.get_pixmap(dpi=120)
            text = read_image(pix.tobytes("png"), ".png")
            ocr_used += 1
        parts.append(text)
    return "\n\n".join(parts)

def read_docx(data):
    from docx import Document
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)


# ---------- pptx ----------

def _collect_shape(shape, out, pictures):
    """Walk one shape: text, tables, charts, groups; remember pictures."""
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    try:
        stype = shape.shape_type
    except Exception:
        stype = None

    if stype == MSO_SHAPE_TYPE.GROUP:
        for s in shape.shapes:
            _collect_shape(s, out, pictures)
        return

    if getattr(shape, "has_text_frame", False) and shape.has_text_frame:
        txt = shape.text_frame.text.strip()
        if txt:
            out.append(txt)

    if getattr(shape, "has_table", False) and shape.has_table:
        for row in shape.table.rows:
            line = " | ".join(c.text.strip() for c in row.cells)
            if line.strip(" |"):
                out.append(line)

    if getattr(shape, "has_chart", False) and shape.has_chart:
        try:
            chart = shape.chart
            if chart.has_title and chart.chart_title.has_text_frame:
                out.append("Chart: " + chart.chart_title.text_frame.text)
            cats = list(chart.plots[0].categories)
            for series in chart.plots[0].series:
                pairs = ", ".join(f"{c}={v}" for c, v in zip(cats, series.values))
                out.append(f"Chart series {series.name}: {pairs}")
        except Exception:
            pass

    if stype == MSO_SHAPE_TYPE.PICTURE:
        pictures.append(shape)


def _read_picture(shape):
    """Return text found in a slide picture, or ''."""
    try:
        image = shape.image
        if len(image.blob) < MIN_IMAGE_BYTES:
            return ""
        ext = "." + image.ext.lower()
        if ext == ".jpe":
            ext = ".jpg"
        if ext not in IMAGE_TYPES:
            return ""
        return read_image(image.blob, ext).strip()
    except Exception:
        return ""


def read_pptx(data):
    from pptx import Presentation
    prs = Presentation(io.BytesIO(data))
    parts = []
    real_text = 0
    used_images = 0

    for i, slide in enumerate(prs.slides, 1):
        out, pictures = [], []
        for shape in slide.shapes:
            _collect_shape(shape, out, pictures)

        if PPTX_READ_IMAGES and _gemini is not None:
            for pic in pictures:
                if used_images >= MAX_PPTX_IMAGES:
                    break
                used_images += 1
                txt = _read_picture(pic)
                if txt:
                    out.append("[Picture] " + txt)

        try:
            if slide.has_notes_slide:
                notes = slide.notes_slide.notes_text_frame.text.strip()
                if notes:
                    out.append("Speaker notes: " + notes)
        except Exception:
            pass

        parts.append(f"Slide {i}")
        parts.extend(out)
        real_text += sum(len(x) for x in out)

    if real_text < 20:
        raise ValueError(
            "no readable text found in this presentation (slides may be pure images). "
            "Check GOOGLE_API_KEY so pictures can be read, or export the deck to PDF "
            "and upload that instead.")
    return "\n".join(parts)


# ---------- tables / images ----------

def df_to_text(df, label):
    rows, cols = df.shape
    lines = [f"{label}: {rows} rows x {cols} columns",
             "Columns: " + ", ".join(map(str, df.columns))]
    num = df.select_dtypes("number")
    if not num.empty:
        lines.append("Numeric summary:\n" + num.describe().round(2).to_string())
    lines.append(f"First {min(rows, MAX_ROWS)} rows:\n" + df.head(MAX_ROWS).to_csv(index=False))
    return "\n".join(lines)


def read_xlsx(data):
    import pandas as pd
    sheets = pd.read_excel(io.BytesIO(data), sheet_name=None)
    return "\n\n".join(df_to_text(df, f"Sheet '{name}'") for name, df in sheets.items())


def read_csv(data):
    import pandas as pd
    df = pd.read_csv(io.BytesIO(data), encoding_errors="replace")
    return df_to_text(df, "Table")


def read_image(data, ext):
    if _gemini is None:
        raise RuntimeError("GOOGLE_API_KEY is missing, so images cannot be read.")
    resp = _gemini.models.generate_content(
        model=config.MODELS["vision"]["name"],
        contents=[
            types.Part.from_bytes(data=data, mime_type=IMAGE_TYPES[ext]),
            "Transcribe all text in this image exactly as written. Then add one short "
            "paragraph describing what the image shows (charts, tables, objects).",
        ],
    )
    return resp.text or ""


def read_file(name, data):
    ext = Path(name).suffix.lower()
    if ext == ".pdf":
        return read_pdf(data)
    if ext == ".docx":
        return read_docx(data)
    if ext == ".pptx":
        return read_pptx(data)
    if ext == ".xlsx":
        return read_xlsx(data)
    if ext == ".csv":
        return read_csv(data)
    if ext in IMAGE_TYPES:
        return read_image(data, ext)
    if ext in TEXT_TYPES:
        return data.decode("utf-8", errors="ignore")
    raise ValueError(f"unsupported file type {ext or '(none)'}; old .xls files need to be saved as .xlsx")