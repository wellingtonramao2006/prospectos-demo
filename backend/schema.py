"""Schema SQLite e migrações herdadas do upstream."""

def preparar_banco(conexao):
    conexao.execute(
        """
        CREATE TABLE IF NOT EXISTS leads (
            place_id TEXT PRIMARY KEY,
            nome TEXT,
            categoria TEXT,
            endereco TEXT,
            nota REAL,
            num_avaliacoes INTEGER,
            whatsapp_link TEXT,
            telefone TEXT,
            query_origem TEXT,
            status TEXT DEFAULT 'novo',
            observacoes TEXT,
            mensagem_gerada TEXT,
            visto_em TEXT,
            atualizado_em TEXT
        )
        """
    )
    conexao.commit()
    migrar_banco(conexao)


def migrar_banco(conexao):
    """Migrações aditivas do schema - roda toda vez que o banco é aberto, é seguro
    rodar múltiplas vezes (idempotente). Nunca recria/apaga tabelas ou dados existentes."""
    # usa índice numérico (não depende do row_factory configurado na conexão do chamador)
    colunas_existentes = {linha[1] for linha in conexao.execute("PRAGMA table_info(leads)")}

    novas_colunas = {
        "tags": "TEXT",
        "proximo_followup": "TEXT",
        "nicho": "TEXT",
        "cidade": "TEXT",
        "follow_ups_enviados": "INTEGER NOT NULL DEFAULT 0",
        "ultimo_followup_em": "TEXT",
        "site_url": "TEXT",
        "site_status": "TEXT",  # 'sem_site' | 'site_ruim'
        "site_problemas": "TEXT",
        "site_checklist": "TEXT",  # JSON {"tem": [...], "falta": [...]} - raio-X do site
        "instagram_url": "TEXT",
        "origem_tipo": "TEXT",
        "origem": "TEXT",
        "origem_url": "TEXT",
        "evidencia": "TEXT",
        "entregue_em": "TEXT",
    }
    for nome, tipo in novas_colunas.items():
        if nome not in colunas_existentes:
            conexao.execute(f"ALTER TABLE leads ADD COLUMN {nome} {tipo}")

    # Backfill: todos os leads anteriores a esta coluna entraram pelo filtro
    # antigo, que só aceitava empresa sem site.
    conexao.execute("UPDATE leads SET site_status = 'sem_site' WHERE site_status IS NULL")

    conexao.execute(
        """
        CREATE TABLE IF NOT EXISTS historico_status (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            place_id TEXT NOT NULL,
            status_anterior TEXT,
            status_novo TEXT NOT NULL,
            alterado_em TEXT NOT NULL
        )
        """
    )

    conexao.execute("CREATE INDEX IF NOT EXISTS idx_hist_status ON historico_status(place_id, alterado_em)")
    conexao.execute("CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status)")
    conexao.execute("CREATE INDEX IF NOT EXISTS idx_leads_nicho ON leads(nicho)")
    conexao.commit()
