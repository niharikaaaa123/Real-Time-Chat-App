# Real-time chat app

Group rooms, private messages and online status, built with Flask, Flask-SocketIO, SQLite, HTML, CSS and JavaScript.

## Features
- Register and sign in, with hashed passwords
- Three group rooms and one-to-one private chats
- Live online/offline indicator and unread highlight
- Last 50 messages of each chat are saved
- Dockerfile and GitHub Actions tests

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000. To try it, sign in as two users in a normal and a private window.

## Run with Docker
```bash
docker build -t chat .
docker run -p 5000:5000 -e SECRET_KEY=change-this chat
```

## Limitations
Runs as a single process, has no CSRF tokens or rate limiting, and new users appear after a page refresh.
