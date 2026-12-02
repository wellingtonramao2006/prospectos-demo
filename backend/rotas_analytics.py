"""Métricas, funil e conversão dos leads locais."""


from datetime import date


from flask import Blueprint, jsonify


import db


from constantes import ESTAGIOS_FUNIL


bp = Blueprint("analytics", __name__)


@bp.route("/api/metricas")
def metricas():
    """Contagens gerais pro dashboard: total de leads ativos, por status, taxa de conversão."""
    if not db.CAMINHO_BANCO.exists():
        return jsonify({"total": 0, "por_status": {}, "taxa_conversao": 0})

    conexao = db.conectar()
    try:
        total = conexao.execute("SELECT COUNT(*) c FROM leads WHERE status != 'ignorado'").fetchone()["c"]
        linhas_por_status = conexao.execute(
            "SELECT status, COUNT(*) c FROM leads WHERE status != 'ignorado' GROUP BY status"
        ).fetchall()
        lembretes_hoje = conexao.execute(
            "SELECT COUNT(*) c FROM leads WHERE status != 'ignorado' AND proximo_followup IS NOT NULL "
            "AND proximo_followup <= ?",
            (date.today().isoformat(),),
        ).fetchone()["c"]
    finally:
        conexao.close()

    por_status = {linha["status"]: linha["c"] for linha in linhas_por_status}
    fechados = por_status.get("fechou", 0)
    taxa_conversao = round(100 * fechados / total, 1) if total else 0

    return jsonify(
        {
            "total": total,
            "por_status": por_status,
            "taxa_conversao": taxa_conversao,
            "lembretes_hoje": lembretes_hoje,
        }
    )


def _contar_funil_por_tabela(conexao, tabela):
    """Quantos leads (ativos, isto é, não ignorados) já alcançaram cada estágio
    do funil. O funil é uma progressão linear (novo → contatado → respondeu →
    fechou): um lead cujo status atual é "respondeu" conta também em "novo" e
    "contatado", mesmo que tenha pulado direto pra lá sem passar pelo bulk-status
    intermediário. "recusou" não pertence ao funil (é uma saída, não avanço)."""
    status_por_lead = conexao.execute(
        f"SELECT status FROM {tabela} WHERE status != 'ignorado'"
    ).fetchall()

    contagem = {estagio: 0 for estagio in ESTAGIOS_FUNIL}
    for linha in status_por_lead:
        status_atual = linha["status"]
        if status_atual not in ESTAGIOS_FUNIL:
            continue  # "recusou": não avançou em nenhum estágio do funil
        indice_atual = ESTAGIOS_FUNIL.index(status_atual)
        for estagio in ESTAGIOS_FUNIL[: indice_atual + 1]:
            contagem[estagio] += 1

    return contagem


def _contar_por_nicho_tabela(conexao, tabela):
    """Total de leads e taxa de conversão (fechou/total) por nicho (já separado da
    cidade), considerando só leads ativos (não ignorados). Ordenado por total desc."""
    linhas = conexao.execute(
        f"""
        SELECT
            nicho,
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'fechou' THEN 1 ELSE 0 END) AS fechados
        FROM {tabela}
        WHERE status != 'ignorado' AND nicho IS NOT NULL AND nicho != ''
        GROUP BY nicho
        ORDER BY total DESC
        """
    ).fetchall()

    nichos = {}
    for linha in linhas:
        nichos[linha["nicho"]] = {
            "total": linha["total"],
            "fechados": linha["fechados"] or 0,
        }
    return nichos


def _nichos_dict_para_lista(nichos):
    lista = []
    for nome, dados in nichos.items():
        total = dados["total"]
        fechados = dados["fechados"]
        taxa_conversao = round(100 * fechados / total, 1) if total else 0
        lista.append({
            "nicho": nome,
            "total": total,
            "fechados": fechados,
            "taxa_conversao": taxa_conversao,
        })
    lista.sort(key=lambda n: n["total"], reverse=True)
    return lista


@bp.route("/api/analytics/funil")
def analytics_funil():
    if not db.CAMINHO_BANCO.exists():
        return jsonify({"estagios": [{"status": s, "total": 0} for s in ESTAGIOS_FUNIL]})

    conexao = db.conectar()
    try:
        contagem = _contar_funil_por_tabela(conexao, "leads")
    finally:
        conexao.close()

    return jsonify({
        "estagios": [{"status": s, "total": contagem[s]} for s in ESTAGIOS_FUNIL],
    })


@bp.route("/api/analytics/por-nicho")
def analytics_por_nicho():
    if not db.CAMINHO_BANCO.exists():
        return jsonify({"nichos": []})

    conexao = db.conectar()
    try:
        nichos = _contar_por_nicho_tabela(conexao, "leads")
    finally:
        conexao.close()

    return jsonify({"nichos": _nichos_dict_para_lista(nichos)})
