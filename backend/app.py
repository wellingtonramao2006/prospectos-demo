"""Servidor HTTP local e interface do ProspectOS Demo."""

import sqlite3
from pathlib import Path

from flask import Flask, abort, jsonify, send_from_directory

import db
import rotas_analytics
import rotas_leads
from schema import preparar_banco

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 1024 * 128
    app.register_blueprint(rotas_leads.bp)
    app.register_blueprint(rotas_analytics.bp)

    conn = sqlite3.connect(db.CAMINHO_BANCO)
    try:
        preparar_banco(conn)
    finally:
        conn.close()

    @app.route("/", defaults={"caminho": "index.html"})
    @app.route("/<path:caminho>")
    def servir_interface(caminho):
        if caminho.startswith("api/"):
            abort(404)
        if not DIST.is_dir():
            return jsonify(erro="Compile a interface com npm run build ou abra o Vite na porta 5173."), 404
        return send_from_directory(DIST, caminho if (DIST / caminho).is_file() else "index.html")

    return app

if __name__ == "__main__":
    from waitress import serve
    serve(create_app(), host="127.0.0.1", port=5000, threads=4)
