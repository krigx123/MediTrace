"""MediTrace Flask API. Serves the built React app from ../frontend/dist when present."""
import os
from datetime import date, datetime
from decimal import Decimal

import pymysql
from bson import ObjectId
from flask import Flask, jsonify, send_from_directory
from flask.json.provider import DefaultJSONProvider
from flask_cors import CORS

import config
from chain import ChainError
from db import close_db, ensure_mongo_indexes
from routes import (alerts, auth, batches, catalog, console, dashboard, donations, forecast, places, prescriptions,
                    reports, stock, verify)
from services import BusinessError
from validation import ValidationError

DIST = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")


class JSON(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        if isinstance(o, datetime):
            return o.isoformat()
        if isinstance(o, date):
            return o.isoformat()
        if isinstance(o, ObjectId):
            return str(o)
        if isinstance(o, bytes):
            return o.hex()
        return super().default(o)


def create_app():
    app = Flask(__name__, static_folder=None)
    app.json = JSON(app)
    app.config["MAX_CONTENT_LENGTH"] = (config.MAX_UPLOAD_MB + 1) * 1024 * 1024
    CORS(app, resources={r"/api/*": {"origins": config.CORS_ORIGINS}})
    for m in (auth, catalog, batches, stock, verify, alerts, donations, prescriptions, dashboard, forecast, reports,
              places, console):
        app.register_blueprint(m.bp)
    app.teardown_appcontext(close_db)

    @app.after_request
    def security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        return resp

    @app.errorhandler(ValidationError)
    def _validation(e):
        return e.response()

    @app.errorhandler(BusinessError)
    def _business(e):
        return jsonify(error=e.message), e.status

    @app.errorhandler(ChainError)
    def _chain(e):
        return jsonify(error=str(e)), 502

    @app.errorhandler(pymysql.MySQLError)
    def _mysql(e):
        code, msg = (e.args + (None, None))[:2]
        if code == 1644:          # SIGNAL from a stored procedure / trigger
            return jsonify(error=msg), 422
        if code == 1062:
            return jsonify(error="Duplicate value: " + str(msg).split("for key")[0]), 409
        if code == 1045:
            app.logger.error("MySQL login failed for user %s. Run `python manage.py reset` (set MYSQL_ROOT_PASSWORD "
                             "in backend/.env first) so the application user is created.", config.MYSQL["user"])
            return jsonify(error="Database login failed: run `python manage.py reset` in backend/ (see README)"), 503
        if code in (3819, 1452, 1451):
            return jsonify(error="Database constraint violated: " + str(msg)), 422
        app.logger.exception(e)
        return jsonify(error="Database error"), 500

    @app.errorhandler(404)
    def _404(e):
        return jsonify(error="Not found"), 404

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def spa(path):
        if path.startswith("api/"):
            return jsonify(error="Not found"), 404
        if os.path.isdir(DIST):
            full = os.path.join(DIST, path)
            if path and os.path.isfile(full):
                return send_from_directory(DIST, path)
            return send_from_directory(DIST, "index.html")
        return jsonify(message="MediTrace API is running. Build the frontend (npm run build) or use the Vite dev server.")

    try:
        ensure_mongo_indexes()
    except Exception as e:
        app.logger.warning("MongoDB not reachable at startup: %s", e)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
