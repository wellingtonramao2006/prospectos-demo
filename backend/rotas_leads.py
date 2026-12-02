"""Rotas do CRM de leads do Google Maps: listagem, funil de status, tags,
observações, follow-up, geração de mensagem, exportação e disparo da busca."""


import csv


import io


import json


import logging


import uuid


from datetime import date, datetime, timedelta


from urllib.parse import urlsplit


from flask import Blueprint, Response, jsonify, request


import db


import diagnostico


from validacao import validar_ids_bulk


from constantes import (
    DIAS_PARA_LEAD_DIFICIL,
    MAX_AREAS_BUSCA_MAPA,
    MAX_CARACTERES_NICHO_BUSCA,
    MAX_CARACTERES_OBSERVACOES,
    MAX_CARACTERES_POR_LINHA_QUERY,
    MAX_CARACTERES_ROTULO_AREA,
    MAX_CARACTERES_TAGS,
    MAX_LINHAS_QUERIES_BUSCA,
    MAX_NICHOS_BUSCA_MAPA,
    RAIO_MAX_METROS,
    RAIO_MIN_METROS,
    STATUS_QUE_ENCERRAM_FOLLOWUP,
    STATUS_VALIDOS,
)


logger = logging.getLogger(__name__)


bp = Blueprint("leads", __name__)


LIMITE_PADRAO_LEADS = 30


LIMITE_MAXIMO_LEADS = 200


def calcular_lead_dificil(status, follow_ups_enviados, ultimo_followup_em):
    """Sinaliza um lead como "difícil" quando já levou pelo menos 1 follow-up e
    passaram mais de DIAS_PARA_LEAD_DIFICIL dias sem avançar de estágio - é só uma
    sugestão visual, a decisão de arquivar continua sempre manual."""
    if status not in ("novo", "contatado"):
        return False
    if not follow_ups_enviados or not ultimo_followup_em:
        return False
    try:
        ultimo = datetime.fromisoformat(ultimo_followup_em)
    except ValueError:
        return False
    return (datetime.now() - ultimo).days > DIAS_PARA_LEAD_DIFICIL


def marcar_lead_dificil(lead_dict):
    lead_dict["lead_dificil"] = calcular_lead_dificil(
        lead_dict.get("status"),
        lead_dict.get("follow_ups_enviados"),
        lead_dict.get("ultimo_followup_em"),
    )
    return lead_dict


def calcular_score(nota, num_avaliacoes, site_status):
    """Score 0-100 pra ordenar a fila de abordagem: nota alta (0-40) + volume de
    avaliações como sinal de negócio estabelecido (0-30) + situação do site
    (sem site 30 > site ruim 22 > site ok 10 - quem nunca teve site tende a
    fechar mais rápido; site ok quase não é lead)."""
    pontos_nota = max(0.0, min((nota or 0) - 4.0, 1.0)) * 40
    pontos_avaliacoes = min(num_avaliacoes or 0, 100) * 0.3
    pontos_site = {"site_ruim": 22, "site_ok": 10}.get(site_status or "", 30)
    return round(pontos_nota + pontos_avaliacoes + pontos_site)


SQL_SCORE = (
    "(MIN(MAX(COALESCE(nota, 0) - 4.0, 0), 1.0) * 40"
    " + MIN(COALESCE(num_avaliacoes, 0), 100) * 0.3"
    " + CASE COALESCE(site_status, '') WHEN 'site_ruim' THEN 22 WHEN 'site_ok' THEN 10 ELSE 30 END)"
)


SITUACOES_SITE_VALIDAS = {"sem_site", "site_ruim", "site_ok"}


def _enriquecer_lead_para_resposta(lead_dict):
    marcar_lead_dificil(lead_dict)
    lead_dict["score"] = calcular_score(
        lead_dict.get("nota"), lead_dict.get("num_avaliacoes"), lead_dict.get("site_status")
    )
    # o raio-X do site sai da API como objeto, não como string JSON
    try:
        lead_dict["site_checklist"] = (
            json.loads(lead_dict["site_checklist"]) if lead_dict.get("site_checklist") else None
        )
    except (TypeError, ValueError):
        lead_dict["site_checklist"] = None
    return lead_dict


def sugerir_proxima_data_followup(follow_ups_enviados):
    """Sugere quantos dias faltam pro próximo follow-up, com cadência crescente
    pra não soar insistente: 1º follow-up +3 dias, 2º +5 dias, 3º em diante +7 dias."""
    if follow_ups_enviados <= 1:
        dias = 3
    elif follow_ups_enviados == 2:
        dias = 5
    else:
        dias = 7
    return (date.today() + timedelta(days=dias)).isoformat()


@bp.route("/api/leads")
def listar_leads():
    """Lista os leads, com filtros opcionais via query string: status, nicho, nota_min, busca.
    Paginado via limit/offset (padrão: 30 por página). Resposta: {leads, tem_mais}."""
    status = request.args.get("status", "").strip()
    nicho = request.args.get("nicho", "").strip()
    nota_min_bruta = request.args.get("nota_min", "").strip()
    busca_texto = request.args.get("busca", "").strip()
    ordenar = request.args.get("ordenar", "").strip()
    if ordenar not in ("", "score"):
        return jsonify({"erro": f"ordenar inválido: {ordenar} (use 'score' ou omita)"}), 400
    site_status_filtro = request.args.get("site_status", "").strip()
    if site_status_filtro and site_status_filtro not in SITUACOES_SITE_VALIDAS:
        return jsonify({"erro": f"site_status inválido: {site_status_filtro}"}), 400
    followup_filtro = request.args.get("followup", "").strip()
    if followup_filtro not in ("", "vencido"):
        return jsonify({"erro": f"followup inválido: {followup_filtro} (use 'vencido' ou omita)"}), 400

    try:
        limit = int(request.args.get("limit", LIMITE_PADRAO_LEADS))
    except ValueError:
        return jsonify({"erro": "limit inválido"}), 400
    limit = max(1, min(limit, LIMITE_MAXIMO_LEADS))

    try:
        offset = int(request.args.get("offset", 0))
    except ValueError:
        return jsonify({"erro": "offset inválido"}), 400
    offset = max(0, offset)

    condicoes = []
    parametros = []

    if status:
        condicoes.append("status = ?")
        parametros.append(status)
    else:
        # por padrão, esconde os leads ignorados da lista principal
        # (só aparecem se o usuário filtrar por status="ignorado" explicitamente)
        condicoes.append("status != 'ignorado'")
    if nicho:
        condicoes.append("nicho = ?")
        parametros.append(nicho)
    if nota_min_bruta:
        try:
            nota_min = float(nota_min_bruta)
        except ValueError:
            return jsonify({"erro": f"nota_min inválida: {nota_min_bruta}"}), 400
        condicoes.append("nota >= ?")
        parametros.append(nota_min)
    if busca_texto:
        condicoes.append("(nome LIKE ? OR endereco LIKE ?)")
        parametros.extend([f"%{busca_texto}%", f"%{busca_texto}%"])
    if site_status_filtro:
        condicoes.append("site_status = ?")
        parametros.append(site_status_filtro)
    if followup_filtro == "vencido":
        condicoes.append("proximo_followup IS NOT NULL AND proximo_followup <= ?")
        parametros.append(date.today().isoformat())

    sql = "SELECT * FROM leads"
    if condicoes:
        sql += " WHERE " + " AND ".join(condicoes)
    if ordenar == "score":
        sql += f" ORDER BY {SQL_SCORE} DESC, nota DESC"
    elif followup_filtro == "vencido":
        sql += " ORDER BY proximo_followup ASC"  # mais atrasado primeiro
    else:
        sql += " ORDER BY visto_em DESC, nota DESC"
    sql += " LIMIT ? OFFSET ?"
    parametros_com_paginacao = [*parametros, limit + 1, offset]

    if not db.CAMINHO_BANCO.exists():
        return jsonify({"leads": [], "tem_mais": False})

    conexao = db.conectar()
    try:
        linhas = conexao.execute(sql, parametros_com_paginacao).fetchall()
    finally:
        conexao.close()

    tem_mais = len(linhas) > limit
    linhas = linhas[:limit]

    return jsonify({
        "leads": [_enriquecer_lead_para_resposta(db.linha_para_dict(linha)) for linha in linhas],
        "tem_mais": tem_mais,
    })


@bp.route("/api/nichos")
def listar_nichos():
    """Lista os valores distintos de nicho (já separado da cidade), pra popular o filtro."""
    if not db.CAMINHO_BANCO.exists():
        return jsonify([])

    conexao = db.conectar()
    try:
        linhas = conexao.execute(
            "SELECT DISTINCT nicho FROM leads WHERE nicho IS NOT NULL AND nicho != '' ORDER BY nicho"
        ).fetchall()
    finally:
        conexao.close()

    return jsonify([linha["nicho"] for linha in linhas])


@bp.route("/api/leads/manual", methods=["POST"])
def criar_lead_manual():
    """Cadastra uma empresa sem site após verificação humana, sem scraping ou API."""
    corpo = request.get_json(silent=True)
    if not isinstance(corpo, dict):
        return jsonify({"erro": "Envie os dados do lead em JSON."}), 400

    nome = str(corpo.get("nome") or "").strip()
    categoria = str(corpo.get("categoria") or "").strip()
    nicho = str(corpo.get("nicho") or "").strip()
    cidade = str(corpo.get("cidade") or "").strip()
    origem = str(corpo.get("origem") or "").strip()
    evidencia = str(corpo.get("evidencia") or "").strip()
    origem_url = str(corpo.get("origem_url") or "").strip()

    if not nome or not cidade or not origem or not evidencia:
        return jsonify({"erro": "Nome, cidade, fonte e evidência observada são obrigatórios."}), 400
    if len(nome) > 200 or len(categoria) > 120 or len(nicho) > 100 or len(cidade) > 120:
        return jsonify({"erro": "Revise os limites de tamanho dos campos do negócio."}), 400
    if len(origem) > 120 or len(evidencia) > MAX_CARACTERES_OBSERVACOES:
        return jsonify({"erro": "Fonte ou evidência excede o limite permitido."}), 400
    if origem_url:
        try:
            url = urlsplit(origem_url)
            host = url.hostname
        except ValueError:
            host = None
            url = None
        if (
            len(origem_url) > 2048
            or url is None
            or url.scheme not in ("http", "https")
            or not host
            or url.username
            or url.password
        ):
            return jsonify({"erro": "A URL da fonte deve começar com http:// ou https://."}), 400

    agora = datetime.now().isoformat(timespec="seconds")
    chave_nome = " ".join(nome.casefold().split())
    chave_cidade = " ".join(cidade.casefold().split())
    place_id = f"manual:{uuid.uuid4().hex}"

    conexao = db.conectar()
    try:
        conexao.execute("BEGIN IMMEDIATE")
        existentes = conexao.execute("SELECT place_id, nome, cidade FROM leads").fetchall()
        duplicado = next(
            (
                lead for lead in existentes
                if " ".join((lead["nome"] or "").casefold().split()) == chave_nome
                and " ".join((lead["cidade"] or "").casefold().split()) == chave_cidade
            ),
            None,
        )
        if duplicado:
            return jsonify({
                "erro": "Já existe um lead com este nome e cidade.",
                "place_id_existente": duplicado["place_id"],
            }), 409

        conexao.execute(
            """
            INSERT INTO leads (
                place_id, nome, categoria, endereco, nota, num_avaliacoes,
                query_origem, status, visto_em, atualizado_em, nicho, cidade,
                site_status, origem_tipo, origem, origem_url, evidencia
            ) VALUES (?, ?, ?, NULL, NULL, NULL, 'Cadastro manual', 'novo', ?, ?, ?, ?,
                      'sem_site', 'manual', ?, ?, ?)
            """,
            (place_id, nome, categoria or None, agora, agora, nicho or None, cidade,
             origem, origem_url or None, evidencia),
        )
        conexao.commit()
    finally:
        conexao.close()

    return jsonify({"ok": True, "place_id": place_id}), 201


@bp.route("/api/leads/<place_id>/status", methods=["POST"])
def atualizar_status(place_id):
    novo_status = (request.json or {}).get("status", "").strip()
    if novo_status not in STATUS_VALIDOS:
        return jsonify({"erro": f"status inválido: {novo_status}"}), 400

    agora = datetime.now().isoformat(timespec="seconds")
    conexao = db.conectar()
    try:
        lead_atual = conexao.execute("SELECT status FROM leads WHERE place_id = ?", (place_id,)).fetchone()
        if lead_atual is None:
            return jsonify({"erro": "lead não encontrado (pode ter sido excluído)"}), 404

        if novo_status in STATUS_QUE_ENCERRAM_FOLLOWUP:
            conexao.execute(
                "UPDATE leads SET status = ?, proximo_followup = NULL, atualizado_em = ? WHERE place_id = ?",
                (novo_status, agora, place_id),
            )
        else:
            conexao.execute(
                "UPDATE leads SET status = ?, atualizado_em = ? WHERE place_id = ?",
                (novo_status, agora, place_id),
            )
        conexao.execute(
            "INSERT INTO historico_status (place_id, status_anterior, status_novo, alterado_em) VALUES (?, ?, ?, ?)",
            (place_id, lead_atual["status"], novo_status, agora),
        )
        conexao.commit()
    finally:
        conexao.close()

    return jsonify({"ok": True})


@bp.route("/api/leads/<place_id>/historico")
def historico_lead(place_id):
    conexao = db.conectar()
    try:
        linhas = conexao.execute(
            "SELECT status_anterior, status_novo, alterado_em FROM historico_status "
            "WHERE place_id = ? ORDER BY alterado_em DESC",
            (place_id,),
        ).fetchall()
    finally:
        conexao.close()

    return jsonify([db.linha_para_dict(linha) for linha in linhas])


@bp.route("/api/leads/<place_id>/entrega", methods=["POST"])
def atualizar_entrega(place_id):
    corpo = request.get_json(silent=True)
    if not isinstance(corpo, dict) or not isinstance(corpo.get("entregue"), bool):
        return jsonify({"erro": "Informe entregue como true ou false."}), 400

    conexao = db.conectar()
    try:
        lead = conexao.execute(
            "SELECT status, entregue_em FROM leads WHERE place_id = ?", (place_id,)
        ).fetchone()
        if lead is None:
            return jsonify({"erro": "lead não encontrado"}), 404
        if corpo["entregue"] and lead["status"] != "fechou":
            return jsonify({"erro": "Só é possível registrar entrega após fechar a venda."}), 409

        entregue_em = (
            lead["entregue_em"] or datetime.now().isoformat(timespec="seconds")
            if corpo["entregue"]
            else None
        )
        conexao.execute(
            "UPDATE leads SET entregue_em = ?, atualizado_em = ? WHERE place_id = ?",
            (entregue_em, datetime.now().isoformat(timespec="seconds"), place_id),
        )
        conexao.commit()
    finally:
        conexao.close()

    return jsonify({"ok": True, "entregue_em": entregue_em})


@bp.route("/api/leads/<place_id>/ignorar", methods=["POST"])
def ignorar_lead(place_id):
    """'Exclui' o lead da lista principal sem apagar do banco - ele nunca mais
    volta a aparecer, nem se a mesma busca for rodada de novo no futuro."""
    conexao = db.conectar()
    try:
        cursor = conexao.execute(
            "UPDATE leads SET status = 'ignorado', proximo_followup = NULL, atualizado_em = ? WHERE place_id = ?",
            (datetime.now().isoformat(timespec="seconds"), place_id),
        )
        conexao.commit()
        if cursor.rowcount == 0:
            return jsonify({"erro": "lead não encontrado"}), 404
    finally:
        conexao.close()

    return jsonify({"ok": True})


@bp.route("/api/leads/bulk-status", methods=["POST"])
def atualizar_status_em_lote():
    """Muda o status de vários leads de uma vez, numa única transação."""
    corpo = request.json or {}
    novo_status = (corpo.get("status") or "").strip()

    place_ids, erro = validar_ids_bulk(corpo.get("place_ids"), "place_id")
    if erro:
        return erro
    if novo_status not in STATUS_VALIDOS:
        return jsonify({"erro": f"status inválido: {novo_status}"}), 400

    agora = datetime.now().isoformat(timespec="seconds")
    conexao = db.conectar()
    try:
        atualizados = 0
        for place_id in place_ids:
            lead_atual = conexao.execute("SELECT status FROM leads WHERE place_id = ?", (place_id,)).fetchone()
            if lead_atual is None:
                continue
            if novo_status in STATUS_QUE_ENCERRAM_FOLLOWUP:
                conexao.execute(
                    "UPDATE leads SET status = ?, proximo_followup = NULL, atualizado_em = ? WHERE place_id = ?",
                    (novo_status, agora, place_id),
                )
            else:
                conexao.execute(
                    "UPDATE leads SET status = ?, atualizado_em = ? WHERE place_id = ?",
                    (novo_status, agora, place_id),
                )
            conexao.execute(
                "INSERT INTO historico_status (place_id, status_anterior, status_novo, alterado_em) VALUES (?, ?, ?, ?)",
                (place_id, lead_atual["status"], novo_status, agora),
            )
            atualizados += 1
        conexao.commit()
    finally:
        conexao.close()

    return jsonify({"ok": True, "atualizados": atualizados})


@bp.route("/api/leads/bulk-ignorar", methods=["POST"])
def ignorar_em_lote():
    """Marca vários leads como ignorados de uma vez, numa única transação."""
    place_ids, erro = validar_ids_bulk((request.json or {}).get("place_ids"), "place_id")
    if erro:
        return erro

    agora = datetime.now().isoformat(timespec="seconds")
    conexao = db.conectar()
    try:
        placeholders = ",".join("?" for _ in place_ids)
        cursor = conexao.execute(
            f"UPDATE leads SET status = 'ignorado', proximo_followup = NULL, atualizado_em = ? WHERE place_id IN ({placeholders})",
            (agora, *place_ids),
        )
        conexao.commit()
        atualizados = cursor.rowcount
    finally:
        conexao.close()

    return jsonify({"ok": True, "atualizados": atualizados})


@bp.route("/api/leads/<place_id>")
def obter_lead(place_id):
    """Um lead pelo place_id, já enriquecido (score, raio-X como objeto).
    Usado pelo cockpit de conversa, que abre direto por URL sem passar pela lista."""
    conexao = db.conectar()
    try:
        linha = conexao.execute("SELECT * FROM leads WHERE place_id = ?", (place_id,)).fetchone()
    finally:
        conexao.close()

    if not linha:
        return jsonify({"erro": "lead não encontrado"}), 404
    return jsonify(_enriquecer_lead_para_resposta(dict(linha)))


@bp.route("/api/leads/<place_id>", methods=["DELETE"])
def excluir_lead_definitivamente(place_id):
    """Apaga a linha do banco de vez - sem volta, sem histórico. Só permite excluir
    leads que já estão com status='ignorado' (proteção contra apagar sem querer um
    lead ativo direto pela API; excluir um ativo primeiro exige ignorá-lo)."""
    conexao = db.conectar()
    try:
        lead = conexao.execute(
            "SELECT status FROM leads WHERE place_id = ?", (place_id,)
        ).fetchone()
        if lead is None:
            return jsonify({"erro": "lead não encontrado"}), 404
        if lead["status"] != "ignorado":
            return jsonify({"erro": "só é possível excluir definitivamente leads já ignorados"}), 400

        conexao.execute("DELETE FROM historico_status WHERE place_id = ?", (place_id,))
        conexao.execute("DELETE FROM leads WHERE place_id = ?", (place_id,))
        conexao.commit()
    finally:
        conexao.close()

    return jsonify({"ok": True})


@bp.route("/api/leads/bulk-excluir", methods=["POST"])
def excluir_em_lote_definitivamente():
    """Apaga várias linhas do banco de vez, numa única transação. Mesma proteção
    da versão individual: só apaga leads já 'ignorado', ignora silenciosamente
    qualquer place_id que não esteja nesse estado."""
    place_ids, erro = validar_ids_bulk((request.json or {}).get("place_ids"), "place_id")
    if erro:
        return erro

    conexao = db.conectar()
    try:
        placeholders = ",".join("?" for _ in place_ids)
        ids_ignorados = [
            linha["place_id"]
            for linha in conexao.execute(
                f"SELECT place_id FROM leads WHERE place_id IN ({placeholders}) AND status = 'ignorado'",
                place_ids,
            ).fetchall()
        ]

        if ids_ignorados:
            placeholders_validos = ",".join("?" for _ in ids_ignorados)
            conexao.execute(
                f"DELETE FROM historico_status WHERE place_id IN ({placeholders_validos})",
                ids_ignorados,
            )
            conexao.execute(
                f"DELETE FROM leads WHERE place_id IN ({placeholders_validos})",
                ids_ignorados,
            )
        conexao.commit()
    finally:
        conexao.close()

    return jsonify({"ok": True, "excluidos": len(ids_ignorados)})


@bp.route("/api/leads/<place_id>/observacoes", methods=["POST"])
def atualizar_observacoes(place_id):
    texto = str((request.json or {}).get("observacoes", ""))
    if len(texto) > MAX_CARACTERES_OBSERVACOES:
        return jsonify({"erro": f"observações muito longas (máximo {MAX_CARACTERES_OBSERVACOES} caracteres)"}), 400

    conexao = db.conectar()
    try:
        cursor = conexao.execute(
            "UPDATE leads SET observacoes = ?, atualizado_em = ? WHERE place_id = ?",
            (texto, datetime.now().isoformat(timespec="seconds"), place_id),
        )
        conexao.commit()
        if cursor.rowcount == 0:
            return jsonify({"erro": "lead não encontrado"}), 404
    finally:
        conexao.close()

    return jsonify({"ok": True})


@bp.route("/api/leads/<place_id>/tags", methods=["POST"])
def atualizar_tags(place_id):
    tags = str((request.json or {}).get("tags", ""))
    if len(tags) > MAX_CARACTERES_TAGS:
        return jsonify({"erro": f"tags muito longas (máximo {MAX_CARACTERES_TAGS} caracteres)"}), 400

    conexao = db.conectar()
    try:
        cursor = conexao.execute(
            "UPDATE leads SET tags = ?, atualizado_em = ? WHERE place_id = ?",
            (tags, datetime.now().isoformat(timespec="seconds"), place_id),
        )
        conexao.commit()
        if cursor.rowcount == 0:
            return jsonify({"erro": "lead não encontrado"}), 404
    finally:
        conexao.close()

    return jsonify({"ok": True})


@bp.route("/api/leads/<place_id>/followup", methods=["POST"])
def atualizar_followup(place_id):
    data = (request.json or {}).get("proximo_followup") or None

    conexao = db.conectar()
    try:
        cursor = conexao.execute(
            "UPDATE leads SET proximo_followup = ?, atualizado_em = ? WHERE place_id = ?",
            (data, datetime.now().isoformat(timespec="seconds"), place_id),
        )
        conexao.commit()
        if cursor.rowcount == 0:
            return jsonify({"erro": "lead não encontrado"}), 404
    finally:
        conexao.close()

    return jsonify({"ok": True})


@bp.route("/api/leads/<place_id>/marcar-followup-enviado", methods=["POST"])
def marcar_followup_enviado(place_id):
    agora = datetime.now().isoformat(timespec="seconds")

    conexao = db.conectar()
    try:
        cursor = conexao.execute(
            "SELECT follow_ups_enviados FROM leads WHERE place_id = ?", (place_id,)
        )
        lead = cursor.fetchone()
        if lead is None:
            return jsonify({"erro": "lead não encontrado"}), 404

        proximo_followup_sugerido = sugerir_proxima_data_followup(
            lead["follow_ups_enviados"] + 1
        )

        conexao.execute(
            """
            UPDATE leads
            SET follow_ups_enviados = follow_ups_enviados + 1,
                ultimo_followup_em = ?,
                proximo_followup = ?,
                atualizado_em = ?
            WHERE place_id = ?
            """,
            (agora, proximo_followup_sugerido, agora, place_id),
        )
        conexao.commit()

        follow_ups_enviados = conexao.execute(
            "SELECT follow_ups_enviados FROM leads WHERE place_id = ?", (place_id,)
        ).fetchone()["follow_ups_enviados"]
    finally:
        conexao.close()

    return jsonify({
        "ok": True,
        "follow_ups_enviados": follow_ups_enviados,
        "ultimo_followup_em": agora,
        "proximo_followup_sugerido": proximo_followup_sugerido,
    })


@bp.route("/api/leads/<place_id>/desfazer-followup-enviado", methods=["POST"])
def desfazer_followup_enviado(place_id):
    """Reverte um 'marcar follow-up enviado' feito por engano, restaurando os
    valores anteriores enviados pelo cliente (capturados antes da marcação)."""
    dados = request.json or {}
    follow_ups_enviados_anterior = dados.get("follow_ups_enviados_anterior")
    ultimo_followup_em_anterior = dados.get("ultimo_followup_em_anterior")
    proximo_followup_anterior = dados.get("proximo_followup_anterior")

    if follow_ups_enviados_anterior is None:
        return jsonify({"erro": "follow_ups_enviados_anterior é obrigatório"}), 400

    conexao = db.conectar()
    try:
        cursor = conexao.execute(
            """
            UPDATE leads
            SET follow_ups_enviados = ?,
                ultimo_followup_em = ?,
                proximo_followup = ?,
                atualizado_em = ?
            WHERE place_id = ?
            """,
            (
                follow_ups_enviados_anterior,
                ultimo_followup_em_anterior,
                proximo_followup_anterior,
                datetime.now().isoformat(timespec="seconds"),
                place_id,
            ),
        )
        if cursor.rowcount == 0:
            return jsonify({"erro": "lead não encontrado"}), 404
        conexao.commit()
    finally:
        conexao.close()

    return jsonify({"ok": True})


@bp.route("/api/leads/<place_id>/diagnostico.pdf")
def baixar_diagnostico(place_id):
    """Gera o diagnóstico local, sem consultar serviços externos."""
    conexao = db.conectar()
    try:
        lead = conexao.execute("SELECT * FROM leads WHERE place_id = ?", (place_id,)).fetchone()
    finally:
        conexao.close()

    if lead is None:
        return jsonify({"erro": "lead não encontrado"}), 404

    if lead["site_status"] == "site_ok":
        return jsonify({
            "erro": "A análise não encontrou falhas técnicas que sustentem este diagnóstico."
        }), 409

    pdf_bytes = diagnostico.gerar_diagnostico_pdf(lead)
    resposta = Response(pdf_bytes, mimetype="application/pdf")
    resposta.headers["Content-Disposition"] = (
        f'attachment; filename="{diagnostico.nome_arquivo_diagnostico(lead["nome"])}"'
    )
    return resposta


@bp.route("/api/exportar")
def exportar_csv():
    """Exporta os leads (respeitando os mesmos filtros da tela) num CSV completo pra download."""
    status = request.args.get("status", "").strip()
    nicho = request.args.get("nicho", "").strip()
    site_status_filtro = request.args.get("site_status", "").strip()

    condicoes = []
    parametros = []
    if status:
        condicoes.append("status = ?")
        parametros.append(status)
    else:
        condicoes.append("status != 'ignorado'")
    if nicho:
        condicoes.append("nicho = ?")
        parametros.append(nicho)
    if site_status_filtro in SITUACOES_SITE_VALIDAS:
        condicoes.append("site_status = ?")
        parametros.append(site_status_filtro)

    sql = "SELECT * FROM leads"
    if condicoes:
        sql += " WHERE " + " AND ".join(condicoes)
    sql += " ORDER BY visto_em DESC, nota DESC"

    conexao = db.conectar()
    try:
        linhas = conexao.execute(sql, parametros).fetchall()
    finally:
        conexao.close()

    saida = io.StringIO()
    escritor = csv.writer(saida)
    escritor.writerow(
        [
            "nome", "categoria", "endereco", "nota", "num_avaliacoes", "status",
            "tags", "whatsapp_link", "telefone", "observacoes", "nicho", "cidade",
            "query_origem", "proximo_followup", "follow_ups_enviados",
            "ultimo_followup_em", "mensagem_gerada",
            "site_status", "site_url", "site_problemas", "instagram_url",
                "origem_tipo", "origem", "origem_url", "evidencia", "entregue_em",
        ]
    )
    def celula_segura(valor):
        if isinstance(valor, str) and valor.lstrip(" ").startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
            return "'" + valor
        return valor

    for lead in linhas:
        escritor.writerow(
            celula_segura(valor) for valor in [
                lead["nome"],
                lead["categoria"],
                lead["endereco"],
                lead["nota"],
                lead["num_avaliacoes"],
                lead["status"],
                lead["tags"] or "",
                lead["whatsapp_link"],
                lead["telefone"] or "",
                lead["observacoes"] or "",
                lead["nicho"] or "",
                lead["cidade"] or "",
                lead["query_origem"] or "",
                lead["proximo_followup"] or "",
                lead["follow_ups_enviados"] or 0,
                lead["ultimo_followup_em"] or "",
                lead["mensagem_gerada"] or "",
                lead["site_status"] or "sem_site",
                lead["site_url"] or "",
                lead["site_problemas"] or "",
                lead["instagram_url"] or "",
                lead["origem_tipo"] or "",
                lead["origem"] or "",
                lead["origem_url"] or "",
                lead["evidencia"] or "",
                lead["entregue_em"] or "",
            ]
        )

    resposta = Response(saida.getvalue(), mimetype="text/csv; charset=utf-8")
    resposta.headers["Content-Disposition"] = "attachment; filename=leads_exportados.csv"
    return resposta

