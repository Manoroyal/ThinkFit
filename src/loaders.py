import io
from pathlib import Path

IMAGES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
TABLES = {".xlsx", ".xlsm", ".xls", ".csv", ".tsv"}
TEXTS = {".txt", ".md", ".log", ".json", ".xml", ".html", ".htm", ".yaml", ".yml"}
ACCEPT = ",".join(sorted({".pdf", ".docx", ".pptx"} | set(IMAGES) | TABLES | TEXTS))
MAX_BYTES = 15 * 1024 * 1024

OCR_PROMPT = ("Extract all text visible in this file exactly as written, keeping the structure "
              "of tables and lists. If there is little or no text, describe the content in "
              "detail instead, including any numbers, labels, or chart values.")


def extract_text(filename, data):
    """Return (text, note). Raises ValueError with a friendly message."""
    if len(data) > MAX_BYTES:
        raise ValueError("File is larger than 15 MB.")
    ext = Path(filename).suffix.lower()
    try:
        if ext == ".pdf":
            return _pdf(data, filename)
        if ext == ".docx":
            return _docx(data)
        if ext == ".pptx":
            return _pptx(data)
        if ext in TABLES:
            return _table(data, ext)
        if ext in IMAGES:
            return _vision(data, IMAGES[ext], filename, "Image read with the vision model")
        if ext in TEXTS:
            return data.decode("utf-8", errors="ignore"), "Text file read"
    except ValueError:
        raise
    except ImportError as e:
        raise ValueError(f"Missing package for {ext} files ({e.name}). Install it with pip.")
    except Exception as e:
        raise ValueError(f"Could not read {filename}: {e}")
    raise ValueError(f"Unsupported file type: {ext or 'unknown'}")


def _vision(data, mime, filename, note):
    from src.llm_clients import call_vision
    r = call_vision(data, mime, OCR_PROMPT)
    return f"[{filename}]\n{r['text']}", note


def _pdf(data, filename):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("This PDF is password protected.")
    pages = reader.pages[:60]
    text = "\n\n".join((p.extract_text() or "") for p in pages)
    if len(text.strip()) >= 100:
        return text, f"{len(pages)} pages read"
    return _vision(data, "application/pdf", filename, "Scanned PDF read with the vision model")


def _docx(data):
    import docx
    d = docx.Document(io.BytesIO(data))
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for t in d.tables:
        for row in t.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts), "Word document read"


def _pptx(data):
    from pptx import Presentation
    out = []
    for i, slide in enumerate(Presentation(io.BytesIO(data)).slides, 1):
        texts = [s.text_frame.text for s in slide.shapes
                 if s.has_text_frame and s.text_frame.text.strip()]
        out.append(f"Slide {i}\n" + "\n".join(texts))
    return "\n\n".join(out), f"{len(out)} slides read"


def _summary(pd, name, df):
    lines = [f"Sheet {name} summary: {len(df)} rows; columns: {', '.join(map(str, df.columns))}"]
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_numeric_dtype(s):
            lines.append(f"Column {c} (numbers): sum={s.sum():.2f}, average={s.mean():.2f}, "
                         f"min={s.min()}, max={s.max()}")
        else:
            top = s.astype(str).value_counts().head(5)
            lines.append(f"Column {c} (text): {s.nunique()} distinct values; most common: "
                         + ", ".join(f"{k} ({v})" for k, v in top.items()))
    return "\n".join(lines)


def _table(data, ext):
    import pandas as pd
    buf = io.BytesIO(data)
    if ext in (".csv", ".tsv"):
        sheets = {"data": pd.read_csv(buf, sep="\t" if ext == ".tsv" else None,
                                      engine="python", encoding_errors="replace")}
    else:
        sheets = pd.read_excel(buf, sheet_name=None)
    parts, total = [], 0
    for name, df in sheets.items():
        df = df.dropna(how="all").dropna(axis=1, how="all")
        if df.empty:
            continue
        total += len(df)
        parts.append(_summary(pd, name, df))
        rows = [f"Row {i}: " + "; ".join(f"{c}={v}" for c, v in r.items() if pd.notna(v))
                for i, (_, r) in enumerate(df.head(3000).iterrows(), 1)]
        for k in range(0, len(rows), 12):
            parts.append(f"Sheet {name}\n" + "\n".join(rows[k:k + 12]))
    if not parts:
        raise ValueError("The spreadsheet has no data.")
    return "\n\n".join(parts), f"{total} rows read"