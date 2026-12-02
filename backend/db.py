"""Conexões ao SQLite isolado da demonstração."""
import os
import sqlite3
from pathlib import Path

DIR_DADOS = Path(os.environ.get("PROSPECTOS_DEMO_DATA", Path(__file__).resolve().parent / ".demo-data"))
DIR_DADOS.mkdir(parents=True, exist_ok=True)
CAMINHO_BANCO = DIR_DADOS / "leads.db"

def conectar():
    conexao = sqlite3.connect(CAMINHO_BANCO, timeout=10)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA journal_mode=WAL")
    conexao.execute("PRAGMA busy_timeout=10000")
    conexao.execute("PRAGMA foreign_keys=ON")
    return conexao


def linha_para_dict(linha):
    return dict(linha)
