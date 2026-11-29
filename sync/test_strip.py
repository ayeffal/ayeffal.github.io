import io
import os
import subprocess
import tempfile
import unittest
from unittest import mock

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

from checks.binaries import check_binary
from checks.pdf_fixture import make_pdf
from sync import strip


def png_bytes(mode="RGBA", color=(255, 0, 0, 0)):
    buf = io.BytesIO()
    Image.new(mode, (6, 4), color).save(buf, "PNG")
    return buf.getvalue()


class Pdf(unittest.TestCase):
    def test_output_has_no_metadata_and_same_pages(self):
        src = make_pdf("Hello", info={"/Author": "Someone", "/Title": "T"})
        out = strip.strip_pdf(src)
        self.assertEqual(check_binary("cv/cv-public.pdf", out), [])
        self.assertEqual(len(PdfReader(io.BytesIO(out)).pages), 1)
        self.assertIn("Hello", PdfReader(io.BytesIO(out)).pages[0].extract_text())

    def test_repeatable(self):
        src = make_pdf("Hello", info={"/Author": "Someone"})
        self.assertEqual(strip.strip_pdf(src), strip.strip_pdf(src))

    def test_file_attachment_removed(self):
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
        self.assertTrue(check_binary("a.pdf", buf.getvalue()))
        self.assertEqual(check_binary("a.pdf", strip.strip_pdf(buf.getvalue())), [])


class Images(unittest.TestCase):
    def test_exif_rotation_applied_and_exif_gone(self):
        exif = Image.Exif()
        exif[0x0112] = 6  # rotate 90 degrees clockwise to display
        exif[0x010F] = "Maker"
        buf = io.BytesIO()
        Image.new("RGB", (8, 4), "white").save(buf, "JPEG", exif=exif)
        out = strip.strip_image(buf.getvalue(), "jpeg")
        self.assertEqual(Image.open(io.BytesIO(out)).size, (4, 8))
        self.assertEqual(check_binary("images/headshot.jpg", out), [])

    def test_png_with_transparency_becomes_valid_jpeg(self):
        out = strip.strip_image(png_bytes(), "jpeg")
        im = Image.open(io.BytesIO(out))
        self.assertEqual((im.format, im.mode), ("JPEG", "RGB"))
        self.assertEqual(im.getpixel((0, 0)), (255, 255, 255))

    def test_png_stays_png_without_text(self):
        from PIL.PngImagePlugin import PngInfo
        info = PngInfo()
        info.add_text("Author", "Someone")
        buf = io.BytesIO()
        Image.new("RGB", (4, 4)).save(buf, "PNG", pnginfo=info)
        out = strip.strip_image(buf.getvalue(), "png")
        self.assertEqual(check_binary("a.png", out), [])

    def test_palette_png(self):
        buf = io.BytesIO()
        Image.new("P", (4, 4)).save(buf, "PNG")
        self.assertEqual(Image.open(io.BytesIO(strip.strip_image(buf.getvalue(), "png"))).size, (4, 4))

    def test_non_image_refused(self):
        with self.assertRaises(ValueError) as cm:
            strip.strip_image(b"not an image", "jpeg")
        self.assertEqual(str(cm.exception), "not a JPEG or PNG")

    def test_gif_refused(self):
        buf = io.BytesIO()
        Image.new("RGB", (2, 2)).save(buf, "GIF")
        with self.assertRaises(ValueError):
            strip.strip_image(buf.getvalue(), "jpeg")


class Cli(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = os.path.realpath(self._tmp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        os.makedirs(os.path.join(self.root, "staging"))
        with open(os.path.join(self.root, "staging", "me.png"), "wb") as fh:
            fh.write(png_bytes("RGB", (1, 2, 3)))
        with open(os.path.join(self.root, "other.png"), "wb") as fh:
            fh.write(png_bytes("RGB", (1, 2, 3)))
        self.cwd = os.getcwd()
        self.addCleanup(os.chdir, self.cwd)

    def run_cli(self, *argv):
        return strip.main(list(argv), cwd=self.root)

    def test_writes_headshot(self):
        self.assertEqual(self.run_cli("staging/me.png", "images/headshot.jpg"), 0)
        self.assertTrue(os.path.isfile(os.path.join(self.root, "images", "headshot.jpg")))

    def test_refuses_source_outside_staging(self):
        self.assertEqual(self.run_cli("other.png", "images/headshot.jpg"), 1)
        self.assertEqual(self.run_cli("staging/../other.png", "images/headshot.jpg"), 1)

    def test_source_on_another_drive_gets_the_normal_message(self):
        with mock.patch("os.path.commonpath", side_effect=ValueError):
            self.assertEqual(self.run_cli("staging/me.png", "images/headshot.jpg"), 1)
        self.assertFalse(os.path.exists(os.path.join(self.root, "images")))

    def test_refuses_other_destination(self):
        self.assertEqual(self.run_cli("staging/me.png", "images/other.jpg"), 1)
        self.assertFalse(os.path.exists(os.path.join(self.root, "images")))


if __name__ == "__main__":
    unittest.main()
