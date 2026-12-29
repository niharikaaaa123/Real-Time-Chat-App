import os
import re
import sqlite3
from functools import wraps

from flask import Flask, g, jsonify, redirect, render_template, request, session, url_for
from flask_socketio import SocketIO, emit, join_room
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or os.urandom(32),
    DATABASE=os.environ.get("DATABASE", "chat.db"),
    SESSION_COOKIE_SAMESITE="Lax",
)
socketio = SocketIO(app, async_mode="threading")

GROUPS = ["#general", "#python", "#jobs"]
online = {}  # username -> number of open tabs


def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def init_db():
    with app.app_context():
        db().executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room TEXT NOT NULL,
                sender TEXT NOT NULL,
                body TEXT NOT NULL,
                sent_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def can_access(user, room):
    """Group rooms are open; a private room is only for its two members."""
    if room in GROUPS:
        return True
    parts = str(room).split(":")
    return len(parts) == 3 and parts[0] == "dm" and user in parts[1:]


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        name = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        row = db().execute("SELECT * FROM users WHERE username = ?", (name,)).fetchone()
        if request.form.get("action") == "register":
            if not re.fullmatch(r"[a-z0-9_]{3,20}", name) or len(password) < 6:
                error = "Use 3-20 letters, numbers or _ for the name, and 6+ characters for the password."
            elif row:
                error = "That username is taken. Try another."
            else:
                db().execute("INSERT INTO users VALUES (?, ?)", (name, generate_password_hash(password)))
                db().commit()
                session["user"] = name
                return redirect(url_for("chat"))
        elif row and check_password_hash(row["password"], password):
            session["user"] = name
            return redirect(url_for("chat"))
        else:
            error = "Wrong username or password."
    return render_template("login.html", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def chat():
    users = [r["username"] for r in db().execute("SELECT username FROM users ORDER BY username")]
    return render_template("chat.html", me=session["user"], groups=GROUPS, users=users)


@app.route("/history/<path:room>")
@login_required
def history(room):
    if not can_access(session["user"], room):
        return jsonify(error="Not allowed"), 403
    rows = db().execute(
        "SELECT room, sender, body, sent_at FROM messages WHERE room = ? ORDER BY id DESC LIMIT 50",
        (room,),
    ).fetchall()
    return jsonify([dict(r) for r in reversed(rows)])


@socketio.on("connect")
def on_connect():
    user = session.get("user")
    if not user:
        return False
    for room in GROUPS:
        join_room(room)
    join_room(f"user:{user}")  # personal channel for private messages
    online[user] = online.get(user, 0) + 1
    emit("presence", sorted(online), broadcast=True)


@socketio.on("disconnect")
def on_disconnect(*_args):
    user = session.get("user")
    if user in online:
        online[user] -= 1
        if online[user] == 0:
            del online[user]
        emit("presence", sorted(online), broadcast=True)


@socketio.on("send")
def on_send(data):
    user = session.get("user")
    if not user or not isinstance(data, dict):
        return
    room = str(data.get("room", ""))
    body = str(data.get("body", "")).strip()[:1000]
    if not body or not can_access(user, room):
        return
    cur = db().execute("INSERT INTO messages (room, sender, body) VALUES (?, ?, ?)", (room, user, body))
    db().commit()
    row = db().execute(
        "SELECT room, sender, body, sent_at FROM messages WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    targets = [room] if room in GROUPS else [f"user:{n}" for n in set(room.split(":")[1:])]
    for target in targets:
        emit("message", dict(row), to=target)


init_db()

if __name__ == "__main__":
    socketio.run(app, port=5000, debug=os.environ.get("FLASK_DEBUG") == "1", allow_unsafe_werkzeug=True)
