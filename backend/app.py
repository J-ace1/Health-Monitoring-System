"""Application factory and entry point.

Run:  flask --app app init-db     (create tables)
      python app.py               (start the dev server)
"""
import os

import click
from flask import Flask, render_template
from werkzeug.exceptions import HTTPException

from config import Config
from extensions import bcrypt, cors, db, jwt
from utils import fail, ok


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    bcrypt.init_app(app)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    from models import TokenBlocklist  # also registers every model
    from routes import auth, dashboard, health, history, notifications
    for module in (auth, dashboard, health, history, notifications):
        app.register_blueprint(module.bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    # ----- JWT: revoked tokens and consistent JSON errors -----
    @jwt.token_in_blocklist_loader
    def _is_revoked(_header, payload):
        return db.session.query(TokenBlocklist.id).filter_by(jti=payload["jti"]).first() is not None

    @jwt.unauthorized_loader
    def _missing(_reason):
        return fail("Authentication required. Send 'Authorization: Bearer <token>'.", 401)

    @jwt.invalid_token_loader
    def _invalid(_reason):
        return fail("Invalid authentication token.", 401)

    @jwt.expired_token_loader
    def _expired(_header, _payload):
        return fail("Your session has expired. Please log in again.", 401)

    @jwt.revoked_token_loader
    def _revoked(_header, _payload):
        return fail("This token was revoked. Please log in again.", 401)

    # ----- Error handlers -----
    @app.errorhandler(HTTPException)
    def _http_error(exc):
        return fail(exc.description, exc.code)

    @app.errorhandler(Exception)
    def _unexpected(exc):
        app.logger.exception("Unhandled error")
        db.session.rollback()
        return fail("An unexpected error occurred.", 500)  # details stay in the server log

    @app.cli.command("init-db")
    def init_db():
        """Create all tables (safe to run repeatedly)."""
        db.create_all()
        click.echo("Database tables created.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")),
            debug=os.environ.get("FLASK_DEBUG") == "1")