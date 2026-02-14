import os
import json
from datetime import datetime

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify,
)
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

# ----------------------
# Config
# ----------------------
# Load .env explicitly from project root and override any existing env vars
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"), override=True)

APP_SECRET = os.getenv("APP_SECRET", "dev-secret-change-me")

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
USERS_FILE = os.path.join(DATA_DIR, "users.json")
MSGS_FILE = os.path.join(DATA_DIR, "messages.json")

# Email config
CONTACT_RECIPIENT = os.getenv("CONTACT_RECIPIENT", "ehabsalama5665666@gmail.com")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")

app = Flask(__name__, static_folder="static")
app.secret_key = APP_SECRET


# ----------------------
# Helpers
# ----------------------

def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def read_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def seed_admin():
    ensure_data_dir()
    users = read_json(USERS_FILE, [])
    if not any(u.get("username") == "admin" for u in users):
        users.append({
            "username": "admin",
            "password": generate_password_hash("admin123"),
            "role": "admin",
            "full_name": "Administrator",
            "bio": "Site admin",
        })
        write_json(USERS_FILE, users)


@app.before_first_request
def init():
    seed_admin()


def current_user():
    user = None
    if "username" in session:
        users = read_json(USERS_FILE, [])
        for u in users:
            if u.get("username") == session.get("username"):
                user = u
                break
    return user


def require_login():
    if not current_user():
        flash("Please log in first.", "error")
        return redirect(url_for("login"))
    return None


def require_admin():
    user = current_user()
    if not user or user.get("role") != "admin":
        flash("Unauthorized: admin only.", "error")
        return redirect(url_for("login"))
    return None


def is_reasonable_email(s: str) -> bool:
    s = (s or "").strip()
    return "@" in s and "." in s and len(s) <= 254


def send_email_via_smtp(subject: str, body: str) -> tuple:
    """Returns (ok, error_message)."""
    if not (SMTP_USER and SMTP_PASS):
        return False, "SMTP_USER/SMTP_PASS not configured"

    try:
        import smtplib
        from email.message import EmailMessage

        msg = EmailMessage()
        msg["From"] = SMTP_USER
        msg["To"] = CONTACT_RECIPIENT
        msg["Subject"] = subject
        msg.set_content(body)

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)

        return True, ""
    except Exception as e:
        return False, str(e)


# ----------------------
# Routes (Pages)
# ----------------------

@app.route("/")
def home():
    return render_template("home.html", user=current_user())


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        users = read_json(USERS_FILE, [])
        for u in users:
            if u.get("username") == username and check_password_hash(u.get("password"), password):
                session["username"] = username
                session["role"] = u.get("role", "user")
                flash("Logged in successfully.", "success")
                return redirect(url_for("profile"))
        flash("Invalid credentials.", "error")
        return redirect(url_for("login"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "success")
    return redirect(url_for("home"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm") or ""
        if not username or not password or password != confirm:
            flash("Invalid input or passwords do not match.", "error")
            return redirect(url_for("register"))
        users = read_json(USERS_FILE, [])
        if any(u.get("username") == username for u in users):
            flash("Username already exists.", "error")
            return redirect(url_for("register"))
        users.append({
            "username": username,
            "password": generate_password_hash(password),
            "role": "user",
            "full_name": username,
            "bio": "",
        })
        write_json(USERS_FILE, users)
        flash("Registered successfully. Please login.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/profile", methods=["GET", "POST"])
def profile():
    redirect_resp = require_login()
    if redirect_resp:
        return redirect_resp
    users = read_json(USERS_FILE, [])
    me = current_user()
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        bio = (request.form.get("bio") or "").strip()
        for u in users:
            if u.get("username") == me.get("username"):
                u["full_name"] = full_name or u.get("full_name", "")
                u["bio"] = bio
                break
        write_json(USERS_FILE, users)
        flash("Profile updated.", "success")
        return redirect(url_for("profile"))
    return render_template("profile.html", user=me)


@app.route("/admin")
def admin():
    redirect_resp = require_admin()
    if redirect_resp:
        return redirect_resp
    users = read_json(USERS_FILE, [])
    messages = read_json(MSGS_FILE, [])
    return render_template("admin.html", users=users, messages=messages)


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = str(request.form.get("name") or "").strip()
        email = str(request.form.get("email") or "").strip()
        message = str(request.form.get("message") or "").strip()
        if not name or not email or not message:
            flash("Please fill out all fields.", "error")
            return redirect(url_for("contact"))
        if not is_reasonable_email(email):
            flash("Please enter a valid email.", "error")
            return redirect(url_for("contact"))
        ensure_data_dir()
        messages = read_json(MSGS_FILE, [])
        payload = {
            "name": name,
            "email": email,
            "message": message,
            "created_at": datetime.utcnow().isoformat() + "Z",
        }
        messages.append(payload)
        write_json(MSGS_FILE, messages)
        ok, err = send_email_via_smtp(
            subject=f"New contact message from {name}",
            body=f"From: {name} <{email}>\n\n{message}\n\n---\nSaved at: {payload['created_at']}",
        )
        if not ok:
            flash("Message saved locally, SMTP not configured.", "error")
        else:
            flash("Message sent successfully.", "success")
        return redirect(url_for("contact"))
    return render_template("contact.html", user=current_user())


# ----------------------
# API (JSON)
# ----------------------

@app.post("/api/contact")
def api_contact():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name") or "").strip()
    email = str(data.get("email") or "").strip()
    message = str(data.get("message") or "").strip()
    if not name or not email or not message:
        return jsonify({"ok": False, "error": "Please fill out all fields."}), 400
    if not is_reasonable_email(email):
        return jsonify({"ok": False, "error": "Please enter a valid email."}), 400
    ensure_data_dir()
    messages = read_json(MSGS_FILE, [])
    payload = {
        "name": name,
        "email": email,
        "message": message,
        "created_at": datetime.utcnow().isoformat() + "Z",
    }
    messages.append(payload)
    write_json(MSGS_FILE, messages)
    ok, err = send_email_via_smtp(
        subject=f"New contact message from {name}",
        body=f"From: {name} <{email}>\n\n{message}\n\n---\nSaved at: {payload['created_at']}",
    )
    if not ok:
        return jsonify({
            "ok": True,
            "emailed": False,
            "message": "Message saved locally, but email wasn't sent. Configure SMTP in .env.",
            "smtp_error": err,
        }), 200
    return jsonify({"ok": True, "emailed": True, "message": "Message sent successfully."}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)