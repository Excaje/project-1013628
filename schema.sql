-- SQLite needs this setting on every new connection.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (trim(username) <> ''),
    password_hash TEXT NOT NULL CHECK (length(password_hash) > 0)
);

CREATE TABLE IF NOT EXISTS workouts (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    workout_date TEXT NOT NULL,  -- YYYY-MM-DD
    title TEXT NOT NULL CHECK (trim(title) <> '')
);

-- Everyone can choose from the same exercise list.
CREATE TABLE IF NOT EXISTS exercises (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (trim(name) <> '')
);

-- A set belongs to one workout. Deleting the workout removes its sets.
CREATE TABLE IF NOT EXISTS sets (
    id INTEGER PRIMARY KEY,
    workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
    exercise_id INTEGER NOT NULL REFERENCES exercises(id),
    weight_kg REAL NOT NULL CHECK (typeof(weight_kg) = 'real' AND weight_kg >= 0),
    reps INTEGER NOT NULL CHECK (typeof(reps) = 'integer' AND reps > 0)
);

CREATE INDEX IF NOT EXISTS workouts_by_user ON workouts(user_id, workout_date);
CREATE INDEX IF NOT EXISTS sets_by_workout ON sets(workout_id);
