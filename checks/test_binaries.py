import io
import unittest

from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import (DictionaryObject, NameObject, ArrayObject,
                           TextStringObject, NumberObject)

from checks import binaries as b
from checks.pdf_fixture import make_pdf

EMAIL = "someone" + "@" + "example" + ".org"


def jpeg(**save):
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "white").save(buf, "JPEG", **save)
    return buf.getvalue()


class Pdf(unittest.TestCase):
    def test_clean_pdf_passes(self):
        self.assertEqual(b.check_binary("a.pdf", make_pdf("Hello")), [])

    def test_author_field_fails(self):
        errs = b.check_binary("a.pdf", make_pdf("Hello", info={"/Author": "Someone"}))
        self.assertEqual(errs, ["a.pdf: PDF Info key /Author is not allowed"])

    def test_email_in_text_fails(self):
        errs = b.check_binary("a.pdf", make_pdf("write to " + EMAIL))
        self.assertEqual(len(errs), 1)
        self.assertNotIn(EMAIL, errs[0])

    def test_mailto_link_fails(self):
        w = PdfWriter()
        page = w.add_blank_page(100, 100)
        link = DictionaryObject({
            NameObject("/Type"): NameObject("/Annot"),
            NameObject("/Subtype"): NameObject("/Link"),
            NameObject("/Rect"): ArrayObject([NumberObject(0)] * 4),
            NameObject("/A"): DictionaryObject({
                NameObject("/S"): NameObject("/URI"),
                NameObject("/URI"): TextStringObject("mailto:" + EMAIL)}),
        })
        page[NameObject("/Annots")] = ArrayObject([w._add_object(link)])
        buf = io.BytesIO()
        w.write(buf)
        self.assertTrue(b.check_binary("a.pdf", buf.getvalue()))

    def test_file_attachment_fails(self):
        w = PdfWriter()
        page = w.add_blank_page(100, 100)
        att = DictionaryObject({
            NameObject("/Type"): NameObject("/Annot"),
            NameObject("/Subtype"): NameObject("/FileAttachment"),
            NameObject("/Rect"): ArrayObject([NumberObject(0)] * 4),
        })
        page[NameObject("/Annots")] = ArrayObject([w._add_object(att)])
        buf = io.BytesIO()
        w.write(buf)
        self.assertIn("a.pdf: page 1 has a file attachment",
                      b.check_binary("a.pdf", buf.getvalue()))

    def test_embedded_file_fails(self):
        w = PdfWriter()
        w.add_blank_page(100, 100)
        w.add_attachment("x.txt", b"data")
        buf = io.BytesIO()
        w.write(buf)
        self.assertIn("a.pdf: PDF has an embedded file", b.check_binary("a.pdf", buf.getvalue()))

    def test_not_a_pdf_fails(self):
        self.assertEqual(b.check_binary("a.pdf", b"hello"),
                         ["a.pdf: content is not a pdf file"])


class Images(unittest.TestCase):
    def test_clean_jpeg_passes(self):
        self.assertEqual(b.check_binary("a.jpg", jpeg()), [])

    def test_exif_fails(self):
        exif = Image.Exif()
        exif[0x010F] = "Maker"
        errs = b.check_binary("a.JPG", jpeg(exif=exif))
        self.assertIn("a.JPG: image metadata exif is not allowed", errs)

    def test_iptc_fails(self):
        data = jpeg()
        seg = b"Photoshop 3.0\0" + b"8BIM" + b"\x04\x04" + b"\0\0" + b"\0\0\0\x02" + b"ab"
        data = data[:2] + b"\xff\xed" + (len(seg) + 2).to_bytes(2, "big") + seg + data[2:]
        self.assertIn("a.jpg: image metadata photoshop is not allowed",
                      b.check_binary("a.jpg", data))

    def test_png_text_chunk_fails(self):
        from PIL.PngImagePlugin import PngInfo
        info = PngInfo()
        info.add_text("Author", "Someone")
        buf = io.BytesIO()
        Image.new("RGB", (4, 4)).save(buf, "PNG", pnginfo=info)
        self.assertTrue(b.check_binary("a.png", buf.getvalue()))

    def test_extension_mismatch_fails(self):
        self.assertEqual(b.check_binary("a.png", jpeg()),
                         ["a.png: content is not a png file"])


class Misc(unittest.TestCase):
    def test_size_limit(self):
        big = b"%PDF" + b"0" * (5 * 1024 * 1024)
        self.assertIn("a.pdf: larger than 5 MB", b.check_binary("a.pdf", big))

    def test_unknown_binary(self):
        self.assertTrue(b.is_unknown_binary(b"\xff\xfe\x00"))
        self.assertTrue(b.is_unknown_binary(b"a\0b"))
        self.assertFalse(b.is_unknown_binary("año".encode()))


if __name__ == "__main__":
    unittest.main()
