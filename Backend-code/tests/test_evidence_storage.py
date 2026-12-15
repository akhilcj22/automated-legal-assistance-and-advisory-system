import base64
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evidence_storage import decode_evidence_image, store_evidence_image


class EvidenceStorageTests(unittest.TestCase):
    def test_accepts_supported_image_signatures(self):
        samples = [
            (b"\x89PNG\r\n\x1a\ncontent", "png", "image/png"),
            (b"\xff\xd8\xffcontent", "jpg", "image/jpeg"),
            (b"RIFF\x04\x00\x00\x00WEBPcontent", "webp", "image/webp"),
        ]
        for raw, extension, mime_type in samples:
            with self.subTest(extension=extension):
                decoded, actual_extension, actual_mime = decode_evidence_image(
                    base64.b64encode(raw).decode("ascii"), 1024
                )
                self.assertEqual(decoded, raw)
                self.assertEqual(actual_extension, extension)
                self.assertEqual(actual_mime, mime_type)

    def test_rejects_invalid_base64(self):
        with self.assertRaises(ValueError):
            decode_evidence_image("not base64!", 1024)

    def test_rejects_non_image_content(self):
        with self.assertRaises(ValueError):
            decode_evidence_image(base64.b64encode(b"hello").decode("ascii"), 1024)

    def test_rejects_oversized_images(self):
        raw = b"\x89PNG\r\n\x1a\n" + (b"x" * 20)
        with self.assertRaises(ValueError):
            decode_evidence_image(base64.b64encode(raw).decode("ascii"), 16)

    def test_storage_uses_generated_private_filename(self):
        raw = b"\x89PNG\r\n\x1a\ncontent"
        with tempfile.TemporaryDirectory() as directory:
            filename = store_evidence_image(
                base64.b64encode(raw).decode("ascii"), directory, 1024
            )
            self.assertRegex(filename, r"^[0-9a-f]{32}\.png$")
            self.assertEqual((Path(directory) / filename).read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()
