"""Metadata stripping for the CV PDF and the headshot.

`python -m sync.strip <src> <dest>`: <src> is a copy under staging/, <dest>
is images/headshot.jpg. The library functions never import `checks`; only
`main()` does (Conventions).
"""

import io
import sys

from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, NameObject

from sync.files import at_repo_root, write_outputs

DESTINATIONS = ("images/headshot.jpg",)


def strip_pdf(data):
    """A new PDF with the same pages and no Info (except /Producer), XMP,
    embedded files or file attachments. Pages are added one by one to a new
    writer: clone_from, append and merge would copy the Info and XMP."""
    reader = PdfReader(io.BytesIO(data))
    writer = PdfWriter()
    for page in reader.pages:
        new = writer.add_page(page)
        for key in ("/Metadata", "/PieceInfo"):
            if key in new:
                del new[key]
        if "/Annots" in new:
            keep = [a for a in new["/Annots"]
                    if a.get_object().get("/Subtype") != "/FileAttachment"]
            new[NameObject("/Annots")] = ArrayObject(keep)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def strip_image(data, kind):
    """`kind` is "jpeg" or "png". The pixels go into a new image, so no
    EXIF, XMP, IPTC, comment or text chunk can follow them."""
    try:
        im = Image.open(io.BytesIO(data))
        if im.format not in ("JPEG", "PNG"):
            raise ValueError
        im = ImageOps.exif_transpose(im)
        im.load()
    except (OSError, ValueError):
        raise ValueError("not a JPEG or PNG") from None
    has_alpha = im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info
    if kind == "jpeg":
        rgba = im.convert("RGBA")
        base = Image.new("RGBA", rgba.size, "white")
        im = Image.alpha_composite(base, rgba).convert("RGB") if has_alpha \
            else im.convert("RGB")
    elif im.mode not in ("L", "RGB", "RGBA", "LA"):
        im = im.convert("RGBA" if has_alpha else "RGB")
    clean = Image.frombytes(im.mode, im.size, im.tobytes())
    out = io.BytesIO()
    if kind == "jpeg":
        clean.save(out, "JPEG", quality=95)
    else:
        clean.save(out, "PNG")
    return out.getvalue()


def _kind(dest):
    return "png" if dest.lower().endswith(".png") else "jpeg"


def main(argv=None, cwd="."):
    import os.path

    from checks import binaries

    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: python -m sync.strip <src under staging/> <dest>")
        return 1
    src, dest = argv
    if not at_repo_root(cwd):
        print("run this from the repo root")
        return 1
    root = os.path.realpath(os.path.join(cwd, "staging"))
    try:
        inside = os.path.commonpath([root, os.path.realpath(os.path.join(cwd, src))]) == root
    except ValueError:  # a path on another drive (Windows)
        inside = False
    if not inside:
        print(f"{src}: must be under staging/")
        return 1
    if dest not in DESTINATIONS:
        print(f"{dest}: destination not allowed")
        return 1
    try:
        with open(os.path.join(cwd, src), "rb") as fh:
            data = fh.read()
    except OSError:
        print(f"{src}: cannot be read")
        return 1
    try:
        out = strip_image(data, _kind(dest))
    except ValueError:
        print(f"{src}: not a JPEG or PNG")
        return 1
    errors = binaries.check_binary(dest, out)
    if errors:
        print("\n".join(errors))
        return 1
    os.chdir(cwd)
    write_outputs({dest: out}, DESTINATIONS)
    print(f"wrote {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
