import os
import hmac
from flask import Flask, render_template, request, redirect, url_for, session

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

SITE_PASSWORD = os.environ.get("SITE_PASSWORD", "SIDDHI 2004 29")


@app.route("/")
def home():
    if not session.get("unlocked"):
        return redirect(url_for("lock"))
    return render_template("index.html")


@app.route("/lock")
def lock():
    return render_template("lock.html")


@app.route("/unlock", methods=["POST"])
def unlock():
    entered = request.form.get("password", "")

    if hmac.compare_digest(entered, SITE_PASSWORD):
        session["unlocked"] = True
        return redirect(url_for("home"))

    return render_template(
        "lock.html",
        error="Incorrect password. Please try again."
    ), 401


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("lock"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
    
