
import os
import hmac
import uuid
from datetime import timedelta
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, send_from_directory, flash, abort
)

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY", "change-this-secret-key-in-render"
)

app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=24)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024 * 1024 + 10 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Website password
SITE_PASSWORD = os.environ.get("SITE_PASSWORD", "SIDDHI DIDU")

UPLOAD_FOLDER = os.environ.get(
    "UPLOAD_FOLDER",
    os.path.join(app.root_path, "uploads")
)

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {
    "jpg", "jpeg", "png", "webp",
    "mp4", "webm", "mov"
}

VIDEO_EXTENSIONS = {"mp4", "webm", "mov"}
MAX_FILE_SIZE = 1024 * 1024 * 1024  # 1 GB


@app.after_request
def set_cache_headers(response):
    if request.endpoint == "static":
        response.headers["Cache-Control"] = (
            "public, max-age=604800, stale-while-revalidate=86400"
        )
    else:
        response.headers["Cache-Control"] = (
            "private, no-cache, max-age=0, must-revalidate"
        )
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

    return response


def is_unlocked():
    return session.get("unlocked") is True


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def get_gallery_files():
    files = []

    for filename in os.listdir(UPLOAD_FOLDER):
        path = os.path.join(UPLOAD_FOLDER, filename)

        if not os.path.isfile(path) or not allowed_file(filename):
            continue

        ext = filename.rsplit(".", 1)[1].lower()

        files.append({
            "name": filename,
            "kind": "video" if ext in VIDEO_EXTENSIONS else "image"
        })

    return sorted(
        files,
        key=lambda item: os.path.getmtime(
            os.path.join(UPLOAD_FOLDER, item["name"])
        ),
        reverse=True
    )


# Website lock screen
@app.route("/")
def home():
    session.clear()
    return redirect(url_for("lock"))


@app.route("/lock")
def lock():
    session.clear()
    return render_template("lock.html")


# Unlock website
@app.route("/unlock", methods=["POST"])
def unlock():
    entered = request.form.get("password", "")

    if hmac.compare_digest(entered, SITE_PASSWORD):
        session.clear()
        session["unlocked"] = True
        session.permanent = True
        return redirect(url_for("profile"))

    return render_template(
        "lock.html",
        error="Incorrect password. Please try again."
    ), 401


# Profile page
@app.route("/profile")
def profile():
    if not is_unlocked():
        return redirect(url_for("lock"))

    return render_template("index.html")


# Gallery page
@app.route("/gallery")
def gallery():
    if not is_unlocked():
        return redirect(url_for("lock"))

    return render_template(
        "gallery.html",
        files=get_gallery_files()
    )


# Upload photos and videos
@app.route("/upload", methods=["GET", "POST"])
def upload_page():
    if not is_unlocked():
        return redirect(url_for("lock"))

    if request.method == "GET":
        return render_template("upload.html")

    uploaded_files = request.files.getlist("files")
    saved_count = 0

    for file in uploaded_files:
        if not file or not file.filename:
            continue

        if not allowed_file(file.filename):
            flash("Unsupported file format. Please choose a photo or video.")
            continue

        extension = file.filename.rsplit(".", 1)[1].lower()
        destination = os.path.join(
            UPLOAD_FOLDER,
            str(uuid.uuid4()) + "." + extension
        )

        size = 0

        try:
            with open(destination, "wb") as output:
                while True:
                    chunk = file.stream.read(1024 * 1024)

                    if not chunk:
                        break

                    size += len(chunk)

                    if size > MAX_FILE_SIZE:
                        raise ValueError("File is too large.")

                    output.write(chunk)

            if size == 0:
                os.remove(destination)
                flash("Empty file cannot be uploaded.")
                continue

            saved_count += 1

        except Exception:
            if os.path.exists(destination):
                os.remove(destination)

            flash("Upload failed. Please check the file and try again.")

    if saved_count:
        flash(f"{saved_count} file(s) uploaded successfully!")

    return redirect(url_for("gallery"))


# DELETE PHOTO OR VIDEO
@app.route("/delete/<path:filename>", methods=["POST"])
def delete_file(filename):
    if not is_unlocked():
        return redirect(url_for("lock"))

    # Prevent path traversal
    filename = os.path.basename(filename)

    if not allowed_file(filename):
        abort(400)

    upload_root = os.path.realpath(UPLOAD_FOLDER)
    file_path = os.path.realpath(
        os.path.join(upload_root, filename)
    )

    # Make sure the file belongs to the uploads folder
    if os.path.dirname(file_path) != upload_root:
        abort(403)

    if os.path.isfile(file_path):
        try:
            os.remove(file_path)
            flash("Memory deleted successfully!")
        except OSError:
            flash("Could not delete this file. Please try again.")
    else:
        flash("File not found.")

    return redirect(url_for("gallery"))


# Display uploaded files
@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    if not is_unlocked():
        return redirect(url_for("lock"))

    return send_from_directory(
        UPLOAD_FOLDER,
        filename,
        conditional=True,
        etag=True
    )


# Logout
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("lock"))


# Upload size error
@app.errorhandler(413)
def file_too_large(error):
    return (
        "The selected upload is too large. Please choose a smaller file.",
        413
    )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
