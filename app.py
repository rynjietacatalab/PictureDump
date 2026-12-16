import hmac
import os
import secrets
import uuid
import warnings
from pathlib import Path

from flask import Flask, redirect, render_template, request, send_from_directory, session, url_for
from PIL import Image, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge


BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_IMAGE_PIXELS = 20_000_000

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    ADMIN_PASSWORD=os.environ.get("ADMIN_PASSWORD"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "").lower() == "true",
)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)


def latest_image():
    images = list(UPLOAD_FOLDER.glob("*.webp"))
    return max(images, key=lambda image: image.stat().st_mtime) if images else None


def render_home(error=None):
    image = latest_image()
    return render_template(
        "index.html",
        image_url=f"/uploads/{image.name}" if image else None,
        error=error,
    )


def is_admin():
    return session.get("admin_authenticated") is True


def valid_csrf_token():
    expected = session.get("_csrf_token", "")
    supplied = request.form.get("csrf_token", "")
    return bool(expected) and bool(supplied) and hmac.compare_digest(expected, supplied)


def csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


@app.context_processor
def inject_csrf_token():
    return {"csrf_token": csrf_token}


def save_upload():
    file = request.files.get("picture")
    if not file or not file.filename:
        return "Choose an image to upload."

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(file.stream)
            if image.format not in ALLOWED_FORMATS:
                return "Use a JPG, PNG, or WebP image."
            if image.width * image.height > MAX_IMAGE_PIXELS:
                return "That image is too large. Try one with fewer pixels."
            image.load()
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")

        filename = f"{uuid.uuid4().hex}.webp"
        image.save(UPLOAD_FOLDER / filename, format="WEBP", quality=88)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        return "That image could not be opened. Try a different file."
    return None


@app.get("/")
def home():
    return render_home()


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if is_admin():
        return render_template("admin.html", authenticated=True)

    error = None
    if request.method == "POST":
        if not valid_csrf_token():
            return render_template("admin.html", authenticated=False, error="Please refresh and try again."), 400
        configured_password = app.config.get("ADMIN_PASSWORD")
        if not configured_password:
            return render_template(
                "admin.html",
                authenticated=False,
                error="Admin login is not configured. Set ADMIN_PASSWORD in the service environment.",
            ), 503
        supplied_password = request.form.get("password", "")
        if hmac.compare_digest(supplied_password, configured_password):
            session.clear()
            session["admin_authenticated"] = True
            csrf_token()
            return redirect(url_for("admin"))
        error = "That password didn't match. Try again."

    if not app.config.get("ADMIN_PASSWORD"):
        error = "Admin login is not configured. Set ADMIN_PASSWORD in the service environment."
    return render_template("admin.html", authenticated=False, error=error)


@app.post("/admin/upload")
def admin_upload():
    if not is_admin():
        return redirect(url_for("admin"))
    if not valid_csrf_token():
        return render_template(
            "admin.html",
            authenticated=True,
            error="Please refresh and try again.",
        ), 400

    error = save_upload()
    if error:
        return render_template("admin.html", authenticated=True, error=error)
    return redirect(url_for("admin", uploaded="1"))


@app.post("/admin/logout")
def admin_logout():
    if not is_admin():
        return redirect(url_for("admin"))
    if not valid_csrf_token():
        return render_template(
            "admin.html",
            authenticated=True,
            error="Please refresh and try again.",
        ), 400
    session.clear()
    return redirect(url_for("admin"))


@app.get("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)


@app.errorhandler(RequestEntityTooLarge)
def file_too_large(_error):
    if is_admin():
        return render_template(
            "admin.html",
            authenticated=True,
            error="That file is over the 8 MB upload limit.",
        ), 413
    return render_home("That file is over the 8 MB upload limit."), 413


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
