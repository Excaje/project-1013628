import sqlite3
from datetime import date
from functools import wraps
from math import isfinite

from flask import current_app, g, redirect, session, url_for


def login_required(view):
    @wraps(view)
    def protected_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return protected_view


def get_db():
    # Reuse one connection during a request.
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db():
    path = current_app.config["DATABASE"]
    path.parent.mkdir(exist_ok=True)
    db = get_db()

    with current_app.open_resource("schema.sql", "r", encoding="utf-8") as file:
        db.executescript(file.read())

    # The exercise names are shared. Never create sample workouts for users.
    if db.execute("SELECT COUNT(*) FROM exercises").fetchone()[0] == 0:
        names = ["Bench press", "Deadlift", "Lat pulldown", "Plank row",
                 "Pull-up", "Push-up", "Shoulder press", "Squat"]
        for name in names:
            db.execute("INSERT INTO exercises (name) VALUES (?)", (name,))
        db.commit()


def validate_workout(title, workout_date, rows, exercises):
    if not 1 <= len(title) <= 80:
        return "Enter a workout name of up to 80 characters."

    try:
        day = date.fromisoformat(workout_date)
    except ValueError:
        return "Enter a valid workout date."
    if day.isoformat() != workout_date or day > date.today():
        return "Choose today or an earlier date."

    if not rows:
        return "Add at least one complete set."
    valid_ids = {str(exercise["id"]) for exercise in exercises}
    for number, (exercise_id, weight, reps) in enumerate(rows, start=1):
        if exercise_id not in valid_ids:
            return f"Choose an exercise for set {number}."
        try:
            kg = float(weight)
        except ValueError:
            return f"Enter a weight in kg for set {number}."
        if not isfinite(kg) or kg < 0 or "_" in weight:
            return f"Use a non-negative weight for set {number}."
        if not reps.isdecimal() or len(reps) > 5 or int(reps) < 1:
            return f"Enter 1 to 99999 whole reps for set {number}."
    return None


def find_personal_bests(rows):
    bests = {}
    for row in rows:
        name = row["name"]
        if name not in bests:
            bests[name] = row
            continue

        # Rows arrive oldest first, so an exact tie keeps the original date.
        best = bests[name]
        if row["weight_kg"] > best["weight_kg"]:
            bests[name] = row
        elif row["weight_kg"] == best["weight_kg"] and row["reps"] > best["reps"]:
            bests[name] = row

    return bests
