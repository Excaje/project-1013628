from pathlib import Path

from flask import Flask, render_template
from helpers import close_db, get_db, init_db


app = Flask(__name__)
app.config["DATABASE"] = Path(app.instance_path) / "gym.db"
app.teardown_appcontext(close_db)

with app.app_context():
    init_db()


@app.get("/")
def home():
    exercises = get_db().execute("SELECT name FROM exercises ORDER BY name").fetchall()
    return render_template("index.html", exercises=exercises)
