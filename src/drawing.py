import base64
import re
import xml.etree.ElementTree as ET

from src.llm_clients import call_llm
from src.tracker import Tracker

DRAW_REQUEST = re.compile(
    r"\b(draw|sketch|illustrate|design|generate|create|make|produce)\b.{0,60}?"
    r"\b(image|picture|drawing|illustration|logo|icon|diagram|flowchart|infographic|"
    r"poster|shape|svg|graphic|cartoon|badge)\b", re.I | re.S)
DRAW_START = re.compile(r"\s*(please\s+)?(draw|sketch|illustrate)\b", re.I)
SVG_SYSTEM = (
    "You are a professional vector illustrator. Reply with ONE complete SVG and nothing else. "
    "Start with <svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 400 300\"> and end with </svg>. "
    "Style: flat design, 3 to 5 harmonious colours, a soft gradient or solid background, bold "
    "simple geometric shapes, a clear centred subject, and generous margins. Build the subject "
    "from several shapes (shadows, highlights, small details) so it does not look empty. Keep "
    "any text to a few short words, and make sure no text overlaps other shapes or runs outside "
    "the canvas. No scripts, no external links or images, no CSS imports. No markdown fences "
    "and no explanation."
)


def is_draw_request(query):
    return bool(DRAW_REQUEST.search(query) or DRAW_START.match(query))


def clean_svg(text):
    """Return a safe, valid SVG string, or None."""
    m = re.search(r"<svg\b.*?</svg>", text or "", re.S | re.I)
    if not m:
        return None
    svg = m.group(0)
    svg = re.sub(r"<script\b.*?</script>", "", svg, flags=re.S | re.I)
    svg = re.sub(r"<foreignObject\b.*?</foreignObject>", "", svg, flags=re.S | re.I)
    svg = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", svg, flags=re.I)
    try:
        root = ET.fromstring(svg)
    except ET.ParseError:
        return None
    if not root.tag.lower().endswith("svg"):
        return None
    return svg


def draw(query):
    """Return (markdown_answer_or_None, tracker)."""
    t = Tracker()
    svg = None
    for attempt in range(2):
        prompt = query if attempt == 0 else query + "\n\nReturn ONLY one valid, complete SVG."
        r = call_llm("large", prompt, system=SVG_SYSTEM, max_tokens=3000)
        t.add_llm("draw", r)
        svg = clean_svg(r["text"])
        if svg:
            break
    if not svg:
        return None, t
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"Here is your drawing:\n\n![drawing](data:image/svg+xml;base64,{b64})", t