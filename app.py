from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, send_from_directory, jsonify
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from pathlib import Path
from datetime import datetime
import sqlite3
import threading
import traceback

from backend.video_processing import process_video

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
DB_PATH = BASE_DIR / "database.db"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {"mp4", "mov", "avi", "mkv", "webm"}

STAGES = [
    ("transcription", "Speech-to-Text"),
    ("translation", "Translation"),
    ("emotion", "Emotion Detection"),
    ("speech", "Speech Generation"),
    ("lip_sync", "Lip Synchronization"),
    ("final_video", "Final Video"),
]


# =========================================================
# DATABASE
# =========================================================

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    try:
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

        # Store live progress separately to preserve existing history data.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS processing_progress (
                job_id INTEGER PRIMARY KEY,
                stage_key TEXT NOT NULL DEFAULT 'upload',
                stage_status TEXT NOT NULL DEFAULT 'completed',
                message TEXT NOT NULL DEFAULT 'Video uploaded',
                updated_at TEXT NOT NULL,
                FOREIGN KEY(job_id) REFERENCES processing_history(id)
                    ON DELETE CASCADE
            )
        """)

        conn.commit()

    finally:
        conn.close()


def mark_abandoned_jobs():
    """Mark processing records left behind by a previous app run as failed."""
    conn = get_db()

    try:
        conn.execute("""
            UPDATE processing_history
            SET status = 'Failed'
            WHERE status = 'Processing'
        """)

        conn.execute("""
            UPDATE processing_progress
            SET stage_status = 'failed',
                message = 'Processing stopped before the application restarted.',
                updated_at = ?
            WHERE job_id IN (
                SELECT id FROM processing_history WHERE status = 'Failed'
            )
              AND stage_status NOT IN ('completed', 'failed')
        """, (datetime.now().isoformat(),))

        conn.commit()

    finally:
        conn.close()


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# =========================================================
# PROGRESS STORAGE
# =========================================================

def update_progress(job_id, stage_key, stage_status, message):
    conn = get_db()

    try:
        conn.execute("""
            INSERT INTO processing_progress
                (job_id, stage_key, stage_status, message, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                stage_key = excluded.stage_key,
                stage_status = excluded.stage_status,
                message = excluded.message,
                updated_at = excluded.updated_at
        """, (
            job_id,
            stage_key,
            stage_status,
            message,
            datetime.now().isoformat()
        ))

        conn.commit()

    finally:
        conn.close()


def get_job_for_user(job_id, user_id):
    conn = get_db()

    try:
        return conn.execute("""
            SELECT h.id, h.original_file, h.output_file,
                   h.target_language, h.status, h.created_at,
                   p.stage_key, p.stage_status, p.message, p.updated_at
            FROM processing_history AS h
            LEFT JOIN processing_progress AS p ON p.job_id = h.id
            WHERE h.id = ? AND h.user_id = ?
        """, (job_id, user_id)).fetchone()

    finally:
        conn.close()


# =========================================================
# BACKGROUND PIPELINE
# =========================================================

def run_pipeline(job_id, user_id, input_path, language):
    """Run the real AI pipeline outside the browser request."""

    try:
        result = process_video(
            str(input_path),
            str(OUTPUT_DIR),
            language,
            progress_callback=lambda stage, status, message: update_progress(
                job_id, stage, status, message
            )
        )

        output_path = Path(result["output_video"])

        if not output_path.is_file():
            raise FileNotFoundError("The final output video does not exist.")

        conn = get_db()

        try:
            conn.execute("""
                UPDATE processing_history
                SET output_file = ?, status = 'Completed'
                WHERE id = ? AND user_id = ?
            """, (output_path.name, job_id, user_id))

            conn.commit()

        finally:
            conn.close()

        update_progress(
            job_id,
            "final_video",
            "completed",
            "The final dubbed video was saved successfully."
        )

    except Exception:
        print("VIDEO PROCESSING ERROR:", flush=True)
        traceback.print_exc()
        app.logger.error(
            "Video processing failed for job %s:\n%s",
            job_id,
            traceback.format_exc()
        )

        conn = get_db()

        try:
            conn.execute("""
                UPDATE processing_history
                SET status = 'Failed'
                WHERE id = ? AND user_id = ?
            """, (job_id, user_id))

            conn.commit()

        finally:
            conn.close()

        current = get_job_for_user(job_id, user_id)
        stage = current["stage_key"] if current else "processing"

        update_progress(
            job_id,
            stage,
            "failed",
            "Processing failed. Please check the terminal for details."
        )


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return render_template("index.html")


# =========================================================
# SIGN UP
# =========================================================

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill all fields.", "error")
            return redirect(url_for("signup"))

        conn = get_db()

        try:
            conn.execute("""
                INSERT INTO users (name, email, password, created_at)
                VALUES (?, ?, ?, ?)
            """, (
                name,
                email,
                generate_password_hash(password),
                datetime.now().isoformat()
            ))
            conn.commit()

        except sqlite3.IntegrityError:
            flash("An account with this email already exists.", "error")
            return redirect(url_for("signup"))

        finally:
            conn.close()

        flash("Account created successfully. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")


# =========================================================
# LOGIN
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db()

        try:
            user = conn.execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()

        finally:
            conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    try:
        active_job = conn.execute("""
            SELECT *
            FROM processing_history
            WHERE user_id = ? AND status = 'Processing'
            ORDER BY id DESC LIMIT 1
        """, (session["user_id"],)).fetchone()

    finally:
        conn.close()

    return render_template(
        "dashboard.html",
        name=session.get("user_name", ""),
        active_job=active_job
    )


# =========================================================
# START PROCESSING
# =========================================================

@app.route("/process", methods=["POST"])
def process():
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please log in again."
        }), 401

    video = request.files.get("video")
    language = request.form.get("language", "Hindi")

    if not video or not video.filename:
        return jsonify({
            "success": False,
            "message": "Please select a video."
        }), 400

    if not allowed_file(video.filename):
        return jsonify({
            "success": False,
            "message": "Unsupported video format."
        }), 400

    user_id = session["user_id"]

    conn = get_db()

    try:
        active_job = conn.execute("""
            SELECT id FROM processing_history
            WHERE user_id = ? AND status = 'Processing'
            LIMIT 1
        """, (user_id,)).fetchone()

        if active_job:
            return jsonify({
                "success": False,
                "message": "A video is already being processed."
            }), 409

        original_name = secure_filename(video.filename)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"{timestamp}_{original_name}"
        input_path = UPLOAD_DIR / filename

        video.save(input_path)

        cursor = conn.execute("""
            INSERT INTO processing_history
                (user_id, original_file, target_language, status, created_at)
            VALUES (?, ?, ?, 'Processing', ?)
        """, (
            user_id,
            filename,
            language,
            datetime.now().isoformat()
        ))

        job_id = cursor.lastrowid
        conn.commit()

    finally:
        conn.close()

    update_progress(
        job_id,
        "upload",
        "completed",
        "Video uploaded successfully."
    )

    worker = threading.Thread(
        target=run_pipeline,
        args=(job_id, user_id, input_path, language),
        daemon=True
    )
    worker.start()

    return jsonify({
        "success": True,
        "job_id": job_id,
        "message": "Video processing started.",
        "progress_url": url_for("job_progress", job_id=job_id)
    }), 202


# =========================================================
# REAL-TIME PROGRESS ENDPOINT
# =========================================================

@app.route("/progress/<int:job_id>")
def job_progress(job_id):
    if "user_id" not in session:
        return jsonify({"error": "Please log in again."}), 401

    job = get_job_for_user(job_id, session["user_id"])

    if not job:
        return jsonify({"error": "Processing job not found."}), 404

    completed_stages = []

    for stage_key, stage_name in STAGES:
        if stage_key == job["stage_key"] and job["stage_status"] == "completed":
            completed_stages.append(stage_key)

    # Build the response using the actual stage stored by the pipeline.
    conn = get_db()

    try:
        progress_row = conn.execute("""
            SELECT stage_key, stage_status, message, updated_at
            FROM processing_progress
            WHERE job_id = ?
        """, (job_id,)).fetchone()

    finally:
        conn.close()

    if progress_row:
        stage_key = progress_row["stage_key"]
        stage_status = progress_row["stage_status"]
        message = progress_row["message"]
        updated_at = progress_row["updated_at"]
    else:
        stage_key = "upload"
        stage_status = "completed"
        message = "Video uploaded successfully."
        updated_at = job["created_at"]

    # Report completion of the whole pipeline only when the database confirms it.
    if job["status"] == "Completed":
        stage_key = "final_video"
        stage_status = "completed"
        message = "The final dubbed video is ready."

    return jsonify({
        "job_id": job_id,
        "status": job["status"],
        "stage_key": stage_key,
        "stage_status": stage_status,
        "message": message,
        "updated_at": updated_at,
        "result_url": (
            url_for("result_page", job_id=job_id)
            if job["status"] == "Completed"
            else None
        )
    })


# =========================================================
# RESULT PAGE
# =========================================================

@app.route("/result/<int:job_id>")
def result_page(job_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    job = get_job_for_user(job_id, session["user_id"])

    if not job or job["status"] != "Completed" or not job["output_file"]:
        flash("The completed result could not be found.", "error")
        return redirect(url_for("dashboard"))

    output_name = job["output_file"]

    return render_template(
        "result.html",
        result={
            "output_video": str(OUTPUT_DIR / output_name)
        },
        output_file=output_name,
        language=job["target_language"]
    )


# =========================================================
# HISTORY
# =========================================================

@app.route("/history")
def history():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db()

    try:
        rows = conn.execute("""
            SELECT * FROM processing_history
            WHERE user_id = ? ORDER BY id DESC
        """, (session["user_id"],)).fetchall()

    finally:
        conn.close()

    return render_template("history.html", rows=rows)


# =========================================================
# OUTPUT VIDEO
# =========================================================

@app.route("/outputs/<filename>")
def output_file(filename):
    return send_from_directory(OUTPUT_DIR, filename)


# =========================================================
# START APPLICATION
# =========================================================

init_db()

if __name__ == "__main__":
    mark_abandoned_jobs()
    app.run(debug=True, use_reloader=False)
