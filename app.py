import os
from flask import Flask, abort, redirect, render_template, request, url_for

import checker
import database


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or os.environ.get("DB_PATH", database.DEFAULT_DB_PATH)

    database.init_db(app.config["DB_PATH"])

    @app.route("/")
    def index():
        path = app.config["DB_PATH"]
        monitors = database.list_monitors(path)
        for monitor in monitors:
            monitor["uptime"] = database.calculate_uptime(monitor["id"], path)
        alerts = database.get_recent_alerts(limit=15, db_path=path)
        return render_template("index.html", monitors=monitors, alerts=alerts)

    @app.route("/monitors", methods=["POST"])
    def add_monitor():
        name = request.form.get("name", "").strip()
        url = request.form.get("url", "").strip()

        if not name or not url.startswith(("http://", "https://")):
            return redirect(url_for("index"))

        database.add_monitor(name, url, db_path=app.config["DB_PATH"])
        return redirect(url_for("index"))

    @app.route("/monitors/<int:monitor_id>")
    def detail(monitor_id):
        path = app.config["DB_PATH"]
        monitor = database.get_monitor(monitor_id, path)
        if not monitor:
            abort(404)

        monitor["uptime"] = database.calculate_uptime(monitor_id, path)
        checks = database.get_recent_checks(monitor_id, limit=30, db_path=path)
        return render_template("detail.html", monitor=monitor, checks=checks)

    @app.route("/monitors/<int:monitor_id>/check", methods=["POST"])
    def check_one(monitor_id):
        path = app.config["DB_PATH"]
        monitor = database.get_monitor(monitor_id, path)
        if not monitor:
            abort(404)

        checker.run_check_for_monitor(monitor, db_path=path)
        if request.form.get("next") == "index":
            return redirect(url_for("index"))
        return redirect(url_for("detail", monitor_id=monitor_id))

    @app.route("/check-all", methods=["POST"])
    def check_all():
        path = app.config["DB_PATH"]
        for monitor in database.list_monitors(path):
            checker.run_check_for_monitor(monitor, db_path=path)
        return redirect(url_for("index"))

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)