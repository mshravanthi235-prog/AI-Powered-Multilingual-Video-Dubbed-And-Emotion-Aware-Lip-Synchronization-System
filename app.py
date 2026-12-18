from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from pathlib import Path
import sqlite3
from datetime import datetime

def process_video(*args, **kwargs):
    from backend.video_processing import process_video as run_processing
    return run_processing(*args, **kwargs)

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
DB_PATH = BASE_DIR / "database.db"

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {"mp4", "mov", "avi", "mkv", "webm"}

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS processing_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            original_file TEXT NOT NULL,
            output_file TEXT,
            target_language TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    conn.commit()
    conn.close()

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("index.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not name or not email or not password:
            flash("Please fill all fields.", "error")
            return redirect(url_for("signup"))

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (name,email,password,created_at) VALUES (?,?,?,?)",
                (name, email, generate_password_hash(password), datetime.now().isoformat())
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            flash("An account with this email already exists.", "error")
            return redirect(url_for("signup"))
        conn.close()

        flash("Account created successfully. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("dashboard.html", name=session["user_name"])

@app.route("/process", methods=["POST"])
def process():
    if "user_id" not in session:
        return redirect(url_for("login"))

    video = request.files.get("video")
    language = request.form.get("language", "Hindi")

    if not video or video.filename == "":
        flash("Please select a video.", "error")
        return redirect(url_for("dashboard"))

    if not allowed_file(video.filename):
        flash("Unsupported video format.", "error")
        return redirect(url_for("dashboard"))

    filename = secure_filename(video.filename)
    input_path = UPLOAD_DIR / filename
    video.save(input_path)

    conn = get_db()
    cursor = conn.execute(
        """INSERT INTO processing_history
           (user_id, original_file, target_language, status, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (session["user_id"], filename, language, "Processing", datetime.now().isoformat())
    )
    history_id = cursor.lastrowid
    conn.commit()
    conn.close()

    try:
        result = process_video(str(input_path), str(OUTPUT_DIR), language)
        output_name = Path(result["output_video"]).name

        conn = get_db()
        conn.execute(
            "UPDATE processing_history SET output_file=?, status=? WHERE id=?",
            (output_name, "Completed", history_id)
        )
        conn.commit()
        conn.close()

        return render_template(
            "result.html",
            result=result,
            output_file=output_name,
            language=language
        )
    except Exception as exc:
        conn = get_db()
        conn.execute(
            "UPDATE processing_history SET status=? WHERE id=?",
            ("Failed", history_id)
        )
        conn.commit()
        conn.close()

        flash(f"Processing failed: {exc}", "error")
        return redirect(url_for("dashboard"))

@app.route("/history")
def history():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM processing_history WHERE user_id=? ORDER BY id DESC",
        (session["user_id"],)
    ).fetchall()
    conn.close()
    return render_template("history.html", rows=rows)

@app.route("/outputs/<filename>")
def output_file(filename):
    return send_from_directory(OUTPUT_DIR, filename)

init_db()

if __name__ == "__main__":
    app.run()
