import secrets
import sqlite3
from datetime import date
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import close_db, find_personal_bests, get_db, init_db, login_required, validate_workout


app = Flask(__name__)
app.config["DATABASE"] = Path(app.instance_path) / "gym.db"
app.teardown_appcontext(close_db)

with app.app_context():
    init_db()

# Keep the session signing key in the local, Git-ignored instance folder.
key_file = Path(app.instance_path) / "session.key"
if not key_file.exists():
    key_file.write_bytes(secrets.token_bytes(32))
app.secret_key = key_file.read_bytes()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


@app.before_request
def check_form_token():
    if "token" not in session:
        session["token"] = secrets.token_hex(24)
    if request.method == "POST" and request.form.get("token") != session["token"]:
        flash("This form has expired. Please try again.", "error")
        return redirect(url_for("home") if "user_id" in session else url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("home"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirmation = request.form.get("confirmation", "")

        if not 3 <= len(username) <= 30:
            flash("Use 3 to 30 characters for your username.", "error")
        elif not 8 <= len(password) <= 128 or not password.strip():
            flash("Use 8 to 128 characters and include a non-space character.", "error")
        elif password != confirmation:
            flash("The passwords do not match.", "error")
        else:
            db = get_db()
            try:
                with db:
                    db.execute(
                        "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                        (username, generate_password_hash(password)),
                    )
            except sqlite3.IntegrityError:
                flash("That username is taken. Choose another one.", "error")
            else:
                flash("Account created. Log in to continue.", "success")
                return redirect(url_for("login"))

    return render_template("auth.html", registering=True)


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("home"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT id, username, password_hash FROM users WHERE username = ?",
            (username,),
        ).fetchone()

        if user and len(password) <= 128 and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("home"))

        flash("Incorrect username or password.", "error")

    return render_template("auth.html", registering=False)


@app.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
@login_required
def home():
    db = get_db()
    exercises = db.execute("SELECT name FROM exercises ORDER BY name").fetchall()
    rows = db.execute(
        """SELECT w.id, w.title, w.workout_date, e.name, s.weight_kg, s.reps
           FROM workouts AS w
           JOIN sets AS s ON s.workout_id = w.id
           JOIN exercises AS e ON e.id = s.exercise_id
           WHERE w.user_id = ?
           ORDER BY w.workout_date DESC, w.id DESC, s.id""",
        (session["user_id"],),
    ).fetchall()

    # Keep the sets of each workout together, even on days with two workouts.
    workouts = {}
    for row in rows:
        if row["id"] not in workouts:
            workouts[row["id"]] = {
                "id": row["id"], "title": row["title"], "date": row["workout_date"], "sets": []
            }
        workouts[row["id"]]["sets"].append(row)

    return render_template("index.html", exercises=exercises,
                           workouts=workouts.values(), set_count=len(rows))


@app.route("/workouts/new", methods=["GET", "POST"])
@app.route("/workouts/<int:workout_id>/edit", methods=["GET", "POST"])
@login_required
def workout_form(workout_id=None):
    db = get_db()
    exercises = db.execute("SELECT id, name FROM exercises ORDER BY name").fetchall()
    today = date.today().isoformat()
    title = ""
    workout_date = today
    rows = []

    if workout_id is not None:
        workout = db.execute(
            "SELECT title, workout_date FROM workouts WHERE id = ? AND user_id = ?",
            (workout_id, session["user_id"]),
        ).fetchone()
        if workout is None:
            abort(404)

        if request.method == "GET":
            title = workout["title"]
            workout_date = workout["workout_date"]
            rows = db.execute(
                "SELECT exercise_id, weight_kg, reps FROM sets WHERE workout_id = ? ORDER BY id",
                (workout_id,),
            ).fetchall()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        ids = request.form.getlist("exercise_id")
        weights = request.form.getlist("weight")
        reps = request.form.getlist("reps")
        if len(ids) == len(weights) == len(reps):
            rows = list(zip(ids, weights, reps))

        workout_date = request.form.get("workout_date", "")
        error = validate_workout(title, workout_date, rows, exercises)
        if error:
            flash(error, "error")
        else:
            # Save the workout and all its sets in one transaction.
            with db:
                if workout_id is None:
                    result = db.execute(
                        "INSERT INTO workouts (user_id, workout_date, title) VALUES (?, ?, ?)",
                        (session["user_id"], workout_date, title),
                    )
                    workout_id = result.lastrowid
                else:
                    result = db.execute(
                        "UPDATE workouts SET title = ?, workout_date = ? WHERE id = ? AND user_id = ?",
                        (title, workout_date, workout_id, session["user_id"]),
                    )
                    if result.rowcount == 0:
                        abort(404)
                    # Replace the previous sets with the submitted list in its new order.
                    db.execute("DELETE FROM sets WHERE workout_id = ?", (workout_id,))

                for exercise_id, weight, count in rows:
                    db.execute(
                        "INSERT INTO sets (workout_id, exercise_id, weight_kg, reps) VALUES (?, ?, ?, ?)",
                        (workout_id, int(exercise_id), float(weight), int(count)),
                    )
            flash("Workout saved.", "success")
            return redirect(url_for("home"))

    return render_template("workout.html", today=today, title=title,
                           editing=workout_id is not None,
                           workout_date=workout_date, exercises=exercises,
                           rows=rows or [("", "", "")])


@app.post("/workouts/<int:workout_id>/delete")
@login_required
def delete_workout(workout_id):
    if request.form.get("confirm") != "yes":
        flash("Confirm deletion before removing a workout.", "error")
        return redirect(url_for("home"))

    db = get_db()
    with db:
        # The foreign key removes the sets belonging to this workout.
        result = db.execute(
            "DELETE FROM workouts WHERE id = ? AND user_id = ?",
            (workout_id, session["user_id"]),
        )
        if result.rowcount == 0:
            abort(404)

    flash("Workout deleted.", "success")
    return redirect(url_for("home"))


@app.get("/records")
@login_required
def records():
    db = get_db()
    totals = db.execute(
        """SELECT COUNT(DISTINCT w.id) AS workouts, COUNT(s.id) AS sets,
                  COALESCE(SUM(s.reps), 0) AS reps
           FROM workouts AS w
           JOIN sets AS s ON s.workout_id = w.id
           WHERE w.user_id = ?""",
        (session["user_id"],),
    ).fetchone()

    # Read the current sets so edits and deletions also update the records.
    rows = db.execute(
        """SELECT e.name, s.weight_kg, s.reps, w.workout_date, w.title
           FROM workouts AS w
           JOIN sets AS s ON s.workout_id = w.id
           JOIN exercises AS e ON e.id = s.exercise_id
           WHERE w.user_id = ?
           ORDER BY e.name, w.workout_date, w.id, s.id""",
        (session["user_id"],),
    )
    bests = find_personal_bests(rows)
    return render_template("records.html", totals=totals, bests=bests)
