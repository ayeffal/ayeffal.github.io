"""Checks for committed binary files: type, size, metadata, hidden text."""

import io

from checks.privacy import scan_text

MAX_BYTES = 5 * 1024 * 1024
EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png")
IMAGE_METADATA_KEYS = ("exif", "xmp", "XML:com.adobe.xmp", "photoshop", "comment")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def is_checked_extension(path):
    return path.lower().endswith(EXTENSIONS)


def is_unknown_binary(data):
    if b"\0" in data:
        return True
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def _kind(data):
    if data.startswith(b"%PDF"):
        return "pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(PNG_SIGNATURE):
        return "png"
    return None


def _check_pdf(path, data):
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    errors = []
    try:
        reader = PdfReader(io.BytesIO(data))
        info = reader.metadata or {}
        for key in sorted(k for k in info if k != "/Producer"):
            errors.append(f"{path}: PDF Info key {key} is not allowed")
        root = reader.trailer["/Root"]
        if "/Metadata" in root:
            errors.append(f"{path}: PDF has XMP metadata")
        names = root.get("/Names")
        if names is not None and "/EmbeddedFiles" in names.get_object():
            errors.append(f"{path}: PDF has an embedded file")
        text = []
        for number, page in enumerate(reader.pages, 1):
            text.append(page.extract_text() or "")
            for annot in page.get("/Annots") or []:
                annot = annot.get_object()
                if annot.get("/Subtype") == "/FileAttachment":
                    errors.append(f"{path}: page {number} has a file attachment")
                action = annot.get("/A")
                if annot.get("/Subtype") == "/Link" and action is not None:
                    uri = action.get_object().get("/URI")
                    if uri:
                        text.append(str(uri))
    except (PyPdfError, KeyError, ValueError, OSError):
        return errors + [f"{path}: cannot be read as a PDF"]
    errors += scan_text("\n".join(text), f"{path} (text)")
    return errors


def _check_image(path, data):
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            keys = set(im.info) & set(IMAGE_METADATA_KEYS)
            if getattr(im, "text", None):
                keys.add("text chunks")
    except (OSError, ValueError):
        return [f"{path}: cannot be read as an image"]
    return [f"{path}: image metadata {k} is not allowed" for k in sorted(keys)]


def check_binary(path, data):
    """Errors for one .pdf, .jpg, .jpeg or .png file."""
    expected = "pdf" if path.lower().endswith(".pdf") else (
        "png" if path.lower().endswith(".png") else "jpeg")
    errors = []
    if len(data) > MAX_BYTES:
        errors.append(f"{path}: larger than 5 MB")
    if _kind(data) != expected:
        return errors + [f"{path}: content is not a {expected} file"]
    check = _check_pdf if expected == "pdf" else _check_image
    return errors + check(path, data)
