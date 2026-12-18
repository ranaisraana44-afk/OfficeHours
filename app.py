"""
OfficeHours - Academic office-hours booking system
Umm Al-Qura University | Project Management Course

Core features (In-Scope):
  1. User accounts with roles (Student / Faculty) - register, login, logout
  2. Faculty manage their office-hour slots (add / delete)
  3. Students book and cancel appointments; faculty see who booked
"""
import os
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (Flask, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "officehours.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-in-production")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    password    TEXT NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('student', 'faculty')),
    department  TEXT
);

CREATE TABLE IF NOT EXISTS slots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    faculty_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    slot_date   TEXT NOT NULL,
    start_time  TEXT NOT NULL,
    end_time    TEXT NOT NULL,
    location    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookings (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    slot_id     INTEGER NOT NULL UNIQUE REFERENCES slots(id) ON DELETE CASCADE,
    student_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    reason      TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
"""


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(seed=True):
    db = sqlite3.connect(DB_PATH)
    db.executescript(SCHEMA)
    if seed and db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        pw = generate_password_hash("123456")
        db.executemany(
            "INSERT INTO users (full_name, email, password, role, department) VALUES (?,?,?,?,?)",
            [
                ("Dr. Ahmed Al-Harbi", "ahmed@uqu.edu.sa", pw, "faculty", "Computer Science"),
                ("Dr. Sara Al-Ghamdi", "sara@uqu.edu.sa", pw, "faculty", "Information Systems"),
                ("Faisal Al-Otaibi", "faisal@uqu.edu.sa", pw, "student", "Computer Science"),
            ],
        )
        # demo slots are always in the coming days, so the demo never looks empty
        day = lambda n: (date.today() + timedelta(days=n)).isoformat()
        db.executemany(
            "INSERT INTO slots (faculty_id, slot_date, start_time, end_time, location) VALUES (?,?,?,?,?)",
            [
                (1, day(2), "10:00", "10:20", "Building 4 - Office 112"),
                (1, day(2), "10:20", "10:40", "Building 4 - Office 112"),
                (1, day(4), "12:00", "12:20", "Building 4 - Office 112"),
                (2, day(3), "09:00", "09:30", "Building 7 - Office 205"),
                (2, day(5), "11:00", "11:30", "Online - Microsoft Teams"),
            ],
        )
        db.commit()
    db.close()


# ---------------------------------------------------------------- helpers
def current_user():
    uid = session.get("user_id")
    if uid is None:
        return None
    return get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


def login_required(role=None):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                flash("Please log in first.", "error")
                return redirect(url_for("login"))
            if role and user["role"] != role:
                flash("You are not allowed to open that page.", "error")
                return redirect(url_for("index"))
            g.user = user
            return view(*args, **kwargs)
        return wrapped
    return decorator


@app.context_processor
def inject_user():
    return {"user": current_user()}


@app.template_filter("nice_date")
def nice_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%a, %d %b %Y")
    except (TypeError, ValueError):
        return value


# ---------------------------------------------------------------- feature 1: accounts
@app.route("/")
def index():
    user = current_user()
    if user is None:
        return redirect(url_for("login"))
    return redirect(url_for("faculty_dashboard" if user["role"] == "faculty" else "student_dashboard"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "student")
        dept = request.form.get("department", "").strip()

        if not name or not email or not password:
            flash("All fields are required.", "error")
        elif not email.endswith("uqu.edu.sa"):
            flash("Please use your university email (@uqu.edu.sa).", "error")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
        elif role not in ("student", "faculty"):
            flash("Invalid role.", "error")
        else:
            try:
                db = get_db()
                db.execute(
                    "INSERT INTO users (full_name, email, password, role, department) VALUES (?,?,?,?,?)",
                    (name, email, generate_password_hash(password), role, dept),
                )
                db.commit()
                flash("Account created. You can log in now.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("This email is already registered.", "error")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome, {user['full_name']}!", "success")
            return redirect(url_for("index"))
        flash("Wrong email or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


# ---------------------------------------------------------------- feature 2: faculty slots
@app.route("/faculty")
@login_required(role="faculty")
def faculty_dashboard():
    slots = get_db().execute(
        """SELECT s.*, b.reason, u.full_name AS student_name, u.email AS student_email
           FROM slots s
           LEFT JOIN bookings b ON b.slot_id = s.id
           LEFT JOIN users u ON u.id = b.student_id
           WHERE s.faculty_id = ?
           ORDER BY s.slot_date, s.start_time""",
        (g.user["id"],),
    ).fetchall()
    booked = sum(1 for s in slots if s["student_name"])
    return render_template("faculty.html", slots=slots, booked=booked,
                           today=date.today().isoformat())


@app.route("/faculty/slots", methods=["POST"])
@login_required(role="faculty")
def add_slot():
    d = request.form.get("slot_date", "")
    start = request.form.get("start_time", "")
    end = request.form.get("end_time", "")
    loc = request.form.get("location", "").strip()
    if not (d and start and end and loc):
        flash("Please fill in all slot fields.", "error")
    elif end <= start:
        flash("End time must be after start time.", "error")
    elif d < date.today().isoformat():
        flash("You cannot add a slot in the past.", "error")
    else:
        db = get_db()
        overlap = db.execute(
            """SELECT 1 FROM slots WHERE faculty_id = ? AND slot_date = ?
               AND start_time < ? AND end_time > ?""",
            (g.user["id"], d, end, start),
        ).fetchone()
        if overlap:
            flash("This slot overlaps with an existing one.", "error")
        else:
            db.execute(
                "INSERT INTO slots (faculty_id, slot_date, start_time, end_time, location) VALUES (?,?,?,?,?)",
                (g.user["id"], d, start, end, loc),
            )
            db.commit()
            flash("Office-hour slot added.", "success")
    return redirect(url_for("faculty_dashboard"))


@app.route("/faculty/slots/<int:slot_id>/delete", methods=["POST"])
@login_required(role="faculty")
def delete_slot(slot_id):
    db = get_db()
    db.execute("DELETE FROM slots WHERE id = ? AND faculty_id = ?", (slot_id, g.user["id"]))
    db.commit()
    flash("Slot deleted.", "success")
    return redirect(url_for("faculty_dashboard"))


# ---------------------------------------------------------------- feature 3: student booking
@app.route("/student")
@login_required(role="student")
def student_dashboard():
    db = get_db()
    faculty_filter = request.args.get("faculty", type=int)
    sql = """SELECT s.*, u.full_name AS faculty_name, u.department
             FROM slots s JOIN users u ON u.id = s.faculty_id
             LEFT JOIN bookings b ON b.slot_id = s.id
             WHERE b.id IS NULL AND s.slot_date >= ?"""
    params = [date.today().isoformat()]
    if faculty_filter:
        sql += " AND s.faculty_id = ?"
        params.append(faculty_filter)
    sql += " ORDER BY s.slot_date, s.start_time"
    available = db.execute(sql, params).fetchall()

    my_bookings = db.execute(
        """SELECT b.id AS booking_id, b.reason, s.*, u.full_name AS faculty_name
           FROM bookings b JOIN slots s ON s.id = b.slot_id
           JOIN users u ON u.id = s.faculty_id
           WHERE b.student_id = ?
           ORDER BY s.slot_date, s.start_time""",
        (g.user["id"],),
    ).fetchall()
    faculty = db.execute(
        "SELECT id, full_name FROM users WHERE role = 'faculty' ORDER BY full_name"
    ).fetchall()
    return render_template("student.html", available=available, my_bookings=my_bookings,
                           faculty=faculty, faculty_filter=faculty_filter)


@app.route("/student/book/<int:slot_id>", methods=["POST"])
@login_required(role="student")
def book_slot(slot_id):
    reason = request.form.get("reason", "").strip()
    if not reason:
        flash("Please write the reason for your visit.", "error")
        return redirect(url_for("student_dashboard"))
    db = get_db()
    try:
        # UNIQUE(slot_id) in the bookings table prevents double booking
        db.execute(
            "INSERT INTO bookings (slot_id, student_id, reason, created_at) VALUES (?,?,?,?)",
            (slot_id, g.user["id"], reason, datetime.now().isoformat(timespec="seconds")),
        )
        db.commit()
        flash("Appointment booked successfully.", "success")
    except sqlite3.IntegrityError:
        flash("Sorry, this slot was just booked by another student.", "error")
    return redirect(url_for("student_dashboard"))


@app.route("/student/cancel/<int:booking_id>", methods=["POST"])
@login_required(role="student")
def cancel_booking(booking_id):
    db = get_db()
    db.execute("DELETE FROM bookings WHERE id = ? AND student_id = ?", (booking_id, g.user["id"]))
    db.commit()
    flash("Appointment cancelled.", "success")
    return redirect(url_for("student_dashboard"))


init_db()

if __name__ == "__main__":
    app.run(debug=True)
