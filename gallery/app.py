"""© 2026 Каменский Ярослав Владиславович. Local control-track image service."""
from io import BytesIO
import os
from pathlib import Path
import re
import unicodedata
from uuid import uuid4
import warnings

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, url_for
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

MIN_SIZE = 10
MAX_SIZE = 2000
MAX_BYTES = 8 * 1024 * 1024
MAX_TEXT = 200
Image.MAX_IMAGE_PIXELS = MAX_SIZE * MAX_SIZE


class NameExists(ValueError):
    """A stored filename or an active reservation already exists."""


def canonical_name(value):
    """Use a bounded filename alphabet and a stable case-insensitive key."""
    value = unicodedata.normalize("NFKC", value).strip().casefold()
    if not re.fullmatch(r"[a-z0-9а-яё _-]{1,80}", value):
        raise ValueError("Use 1–80 letters, digits, spaces, _ or - in the name")
    return re.sub(r" +", "-", value)


def store_jpeg(folder, content, name):
    """Reserve name exclusively, then publish an atomic JPEG from this folder."""
    destination = folder / (name + ".jpg")
    lock = folder / (name + ".lock")
    staging = folder / ("." + uuid4().hex + ".part")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as error:
        raise NameExists("Image name is already taken") from error
    try:
        os.close(fd)
        if destination.exists():
            raise NameExists("Image name is already taken")
        staging.write_bytes(content)
        os.replace(staging, destination)
    finally:
        staging.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
    return destination.name


def jpeg_bytes(image):
    """Encode only pixel data, discarding uploaded metadata."""
    stream = BytesIO()
    image.save(stream, format="JPEG", quality=90)
    return stream.getvalue()


def uploaded_jpeg(payload):
    """Decode only bounded JPEG/PNG data and re-encode as RGB JPEG."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(payload)) as image:
                if image.format not in {"JPEG", "PNG"}:
                    raise ValueError("Only JPEG and PNG are accepted")
                if not (1 <= image.width <= MAX_SIZE and 1 <= image.height <= MAX_SIZE):
                    raise ValueError("Uploaded image must be at most 2000 × 2000")
                image.load()
                image = ImageOps.exif_transpose(image)
                if image.mode in {"RGBA", "LA"} or (image.mode == "P" and "transparency" in image.info):
                    rgba = image.convert("RGBA")
                    result = Image.new("RGB", image.size, "white")
                    result.paste(rgba, mask=rgba.getchannel("A"))
                else:
                    result = image.convert("RGB")
                return jpeg_bytes(result)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as error:
        raise ValueError("Invalid or oversized image") from error


def create_app(config=None):
    """Create an app with storage configured from trusted server settings."""
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_BYTES,
        IMAGE_STORAGE=os.environ.get("IMAGE_STORAGE", str(Path(__file__).parent / "data/images")),
    )
    if config:
        app.config.update(config)
    storage = Path(app.config["IMAGE_STORAGE"]).resolve()
    storage.mkdir(parents=True, exist_ok=True)

    @app.get("/")
    def index():
        return redirect(url_for("makeimage"))

    @app.get("/login")
    def login():
        return jsonify(author="1153319")

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.route("/makeimage", methods=["GET", "POST"])
    def makeimage():
        if request.method == "GET":
            return render_template("makeimage.html", values={"width": 640, "height": 360, "text": "Hello, Pillow!"})
        values = {key: request.form.get(key, "") for key in ("width", "height", "text")}
        try:
            if not all(re.fullmatch(r"[0-9]{1,4}", values[key]) for key in ("width", "height")):
                raise ValueError
            width, height = int(values["width"]), int(values["height"])
            if not (MIN_SIZE <= width <= MAX_SIZE and MIN_SIZE <= height <= MAX_SIZE):
                raise ValueError
        except ValueError:
            return render_template("makeimage.html", values=values, message="Invalid image size"), 400
        if len(values["text"]) > MAX_TEXT:
            return render_template("makeimage.html", values=values, message="Text must be at most 200 characters"), 400
        image = Image.new("RGB", (width, height), "#eeeeee")
        draw = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=min(40, max(10, min(width, height) // 5)))
        left, top, right, bottom = draw.multiline_textbbox((0, 0), values["text"], font=font, align="center")
        draw.multiline_text(
            ((width - right + left) / 2 - left, (height - bottom + top) / 2 - top),
            values["text"], font=font, fill="#20363f", align="center",
        )
        content = jpeg_bytes(image)
        filename = store_jpeg(storage, content, "generated-" + uuid4().hex)
        response = send_file(BytesIO(content), mimetype="image/jpeg", download_name=filename)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.route("/load_image", methods=["GET", "POST"])
    def load_image():
        if request.method == "GET":
            return render_template("upload.html")
        upload = request.files.get("image")
        if upload is None or not upload.filename:
            return render_template("upload.html", message="Choose an image file"), 400
        name = request.form.get("name", "").strip() or Path(upload.filename).stem
        try:
            name = canonical_name(name)
            content = uploaded_jpeg(upload.read(MAX_BYTES + 1))
            store_jpeg(storage, content, name)
        except NameExists as error:
            return render_template("upload.html", message=str(error), name=name), 409
        except ValueError as error:
            return render_template("upload.html", message=str(error), name=name), 400
        return redirect(url_for("images"), code=303)

    @app.get("/images")
    def images():
        files = sorted(
            (p.name for p in storage.glob("*.jpg") if p.is_file() and not p.is_symlink()
             and re.fullmatch(r"[a-z0-9а-яё_-]{1,80}\.jpg", p.name)),
            key=lambda value: value,
        )
        return render_template("gallery.html", images=files)

    @app.get("/files/<filename>")
    def image_file(filename):
        if not re.fullmatch(r"[a-z0-9а-яё_-]{1,80}\.jpg", filename):
            abort(404)
        file = storage / filename
        if not file.is_file() or file.is_symlink():
            abort(404)
        response = send_file(file, mimetype="image/jpeg")
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        return render_template("upload.html", message="Request is larger than 8 MiB"), 413

    return app


app = create_app()
