import glob
import os

FIXTURES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
FIXTURES_PRESENT = bool(glob.glob(os.path.join(FIXTURES_DIR, "TRB*.pdf")))


def word(x0, text, top=100.0):
    """Return a pdfplumber-style word dict for parser tests."""
    return {"x0": float(x0), "top": float(top), "text": text}
