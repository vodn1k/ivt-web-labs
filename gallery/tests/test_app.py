"""© 2026 Ярослав Каменский. Test data stays in the project."""
from io import BytesIO
from pathlib import Path
from uuid import uuid4
import shutil
import unittest

from PIL import Image, ImageStat
from app import create_app
from concurrent.futures import ThreadPoolExecutor


class ImageServiceTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(__file__).resolve().parents[1] / ".test-storage" / uuid4().hex
        self.app = create_app({"TESTING": True, "IMAGE_STORAGE": self.folder})
        self.client = self.app.test_client()

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def picture(self, size=(32, 24), fmt="PNG"):
        stream = BytesIO()
        Image.new("RGB", size, "red").save(stream, format=fmt)
        stream.seek(0)
        return stream

    def test_login_and_form(self):
        self.assertEqual(self.client.get("/login").json, {"author": "1153319"})
        data = self.client.get("/makeimage").data
        for value in (b'method="POST"', b'enctype="application/x-www-form-urlencoded"',
                      b'name="width"', b'name="height"', b'name="text"'):
            self.assertIn(value, data)

    def test_raw_jpeg_and_storage(self):
        r = self.client.post("/makeimage", data={"width": "320", "height": "180", "text": "Hello"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.mimetype, "image/jpeg")
        self.assertTrue(r.data.startswith(bytes([255, 216])))
        with Image.open(BytesIO(r.data)) as image:
            self.assertEqual(image.size, (320, 180))
            self.assertGreater(sum(ImageStat.Stat(image).var), 0)
        self.assertEqual(len(list(self.folder.glob("*.jpg"))), 1)

    def test_invalid_sizes(self):
        for width, height in (("0", "100"), ("-1", "100"), ("abc", "100"),
                              ("12.5", "100"), ("2001", "100"), ("10", "0"),
                              ("", "100"), ("9", "10")):
            r = self.client.post("/makeimage", data={"width": width, "height": height, "text": "x"})
            self.assertEqual(r.status_code, 400)
            self.assertIn(b"Invalid image size", r.data)
            self.assertIn(b"<form", r.data)
        self.assertEqual(list(self.folder.glob("*.jpg")), [])

    def test_boundaries_multipart_and_unique_names(self):
        for _ in range(2):
            r = self.client.post("/makeimage", data={"width": "10", "height": "2000", "text": ""},
                                 content_type="multipart/form-data")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(Image.open(BytesIO(r.data)).size, (10, 2000))
        self.assertEqual(len(list(self.folder.glob("*.jpg"))), 2)
        self.assertEqual(self.client.post("/makeimage", data={
            "width": "30", "height": "30", "text": "x" * 201}).status_code, 400)

    def test_upload_reencode_and_gallery(self):
        r = self.client.post("/load_image", data={"name": "sample", "image": (self.picture(), "x.png")})
        self.assertEqual(r.status_code, 303)
        with Image.open(self.folder / "sample.jpg") as image:
            self.assertEqual(image.format, "JPEG")
        self.assertIn(b"sample.jpg", self.client.get("/images").data)
        with self.client.get("/files/sample.jpg") as response:
            self.assertEqual(response.mimetype, "image/jpeg")

    def test_duplicate_does_not_replace(self):
        for expected in (303, 409):
            r = self.client.post("/load_image", data={"name": "Same", "image": (self.picture(), "x.png")})
            self.assertEqual(r.status_code, expected)
        self.assertEqual(len(list(self.folder.glob("*.jpg"))), 1)

    def test_autofill_filename(self):
        r = self.client.post("/load_image", data={"name": "", "image": (self.picture(), "camera.png")})
        self.assertEqual(r.status_code, 303)
        self.assertTrue((self.folder / "camera.jpg").exists())

    def test_traversal_invalid_names(self):
        for name in ("../../outside", "/absolute", ".", "a/b", "a\\b", "x" * 81):
            r = self.client.post("/load_image", data={"name": name, "image": (self.picture(), "x.png")})
            self.assertEqual(r.status_code, 400, name)
        self.assertEqual(self.client.get("/files/../app.py").status_code, 404)
        self.assertEqual(list(self.folder.glob("*.jpg")), [])

    def test_invalid_pixels_and_format(self):
        for stream in (BytesIO(b"not image"), self.picture((2001, 10)), self.picture(fmt="GIF")):
            r = self.client.post("/load_image", data={"name": "bad", "image": (stream, "x.png")})
            self.assertEqual(r.status_code, 400)
        self.assertEqual(list(self.folder.glob("*.jpg")), [])
        self.assertEqual(self.client.post("/load_image").status_code, 400)

    def test_body_limit_and_foreign_files(self):
        r = self.client.post("/load_image", data=b"x" * (8 * 1024 * 1024 + 1),
                             content_type="application/octet-stream")
        self.assertEqual(r.status_code, 413)
        (self.folder / "ignored.txt").write_text("not an image")
        self.assertNotIn(b"ignored.txt", self.client.get("/images").data)
        self.assertEqual(self.client.get("/files/ignored.txt").status_code, 404)


    def test_concurrent_uploads_cannot_overwrite(self):
        def upload(_):
            with self.app.test_client() as client:
                return client.post("/load_image", data={
                    "name": "parallel", "image": (self.picture(), "x.png")}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(upload, [1, 2]))
        self.assertEqual(sorted(statuses), [303, 409])
        self.assertEqual(len(list(self.folder.glob("*.jpg"))), 1)
        self.assertEqual(list(self.folder.glob("*.lock")), [])
        self.assertEqual(list(self.folder.glob("*.part")), [])

    def test_gallery_ignores_symlinks(self):
        (self.folder / "linked.jpg").symlink_to(Path(__file__))
        self.assertNotIn(b"linked.jpg", self.client.get("/images").data)
        self.assertEqual(self.client.get("/files/linked.jpg").status_code, 404)

    def test_transparent_png_gets_white_background(self):
        stream = BytesIO()
        Image.new("RGBA", (20, 20), (255, 0, 0, 0)).save(stream, format="PNG")
        stream.seek(0)
        self.assertEqual(self.client.post("/load_image", data={
            "name": "alpha", "image": (stream, "alpha.png")}).status_code, 303)
        with Image.open(self.folder / "alpha.jpg") as image:
            self.assertTrue(all(channel >= 250 for channel in image.getpixel((10, 10))))

    def test_escaping_and_health(self):
        r = self.client.post("/makeimage", data={
            "width": "x", "height": "10", "text": "<script>alert(1)</script>"})
        self.assertNotIn(b"<script>alert(1)</script>", r.data)
        self.assertEqual(self.client.get("/health").json, {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
