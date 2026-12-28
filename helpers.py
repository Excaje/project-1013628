import sqlite3
from functools import wraps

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
