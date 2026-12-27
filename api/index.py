"""Vercel WSGI entry point for Course Signal."""

from __future__ import annotations

from contextlib import closing

from flask import Flask, jsonify, send_from_directory
from urllib.parse import unquote

import server

app = Flask(__name__)


@app.get("/")
def dashboard():
    return send_from_directory(server.APP_DIR, "landing.html")


@app.get("/dashboard.html")
def dashboard_page():
    return send_from_directory(server.APP_DIR, "index.html")


@app.get("/<path:filename>")
def asset(filename: str):
    # Static assets are copied into the app directory during the Vercel build.
    # Keep API paths above this route, then let Flask safely resolve nested
    # assets such as entry.css, manifest.json, and assets/*.svg.
    return send_from_directory(server.APP_DIR, filename)


@app.get("/api/health")
def health():
    with closing(server.connection()) as db:
        run = dict(db.execute("SELECT * FROM ingestion_run ORDER BY id DESC LIMIT 1").fetchone())
    return jsonify({"ok": True, "institution": server.INSTITUTION["id"], "ingestion": run})


@app.get("/api/institution")
def institution():
    keys = ("id", "name", "dashboard_title", "measurement", "source", "terms", "default_course", "capabilities")
    return jsonify({key: server.INSTITUTION[key] for key in keys})


@app.get("/api/courses")
def courses():
    with closing(server.connection()) as db:
        rows = db.execute(
            "SELECT course_code, MAX(course_title) AS title, COUNT(*) AS term_count "
            "FROM course_term_aggregate WHERE institution_id=? GROUP BY course_code ORDER BY course_code",
            (server.INSTITUTION["id"],),
        ).fetchall()
    return jsonify([{"code": row["course_code"], "title": row["title"], "term_count": row["term_count"]} for row in rows])


@app.get("/api/courses/<path:code>/history")
def history(code: str):
    from flask import request
    return jsonify(server.course_rows(unquote(code), request.args.get("term", server.INSTITUTION["terms"][0])))


@app.get("/api/courses/<path:code>/forecast")
def forecast(code: str):
    from flask import request
    return jsonify(server.forecast_payload(unquote(code), request.args.get("term", server.INSTITUTION["terms"][0])))


@app.get("/api/courses/<path:code>/live-status")
def live_status(code: str):
    return jsonify(server.live_status(unquote(code)))
