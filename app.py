"""
app.py — Servidor Flask: ponto de entrada da aplicação.

Rotas da API:
  GET  /                          → interface web (index.html)
  POST /api/validar               → validação de formato dos dados
  POST /api/transacao             → criar nova transação (AFD em q0)
  GET  /api/transacao/<id>        → consultar estado atual
  POST /api/transacao/<id>/evento → disparar evento no AFD
  GET  /api/transacoes            → listar todas + estatísticas
  POST /api/fraude/processar      → enviar valor ao AP
  POST /api/fraude/resetar        → resetar o AP
  GET  /api/fraude/estado         → estado atual do AP
  GET  /api/afd/definicao         → definição formal do AFD (para documentação)
"""

from flask import Flask, request, jsonify, render_template
from validador import ValidadorTransacao, valor_para_float
from afd import RepositorioTransacoes, DELTA, STATE_LABEL, STATE_TYPE, Q0, F
from ap import AutomatoPilha

app = Flask(__name__)

# Instâncias globais (estado da aplicação em memória)
repositorio  = RepositorioTransacoes()
validador    = ValidadorTransacao()
automato_ap  = AutomatoPilha()


# ---------------------------------------------------------------------------
# Interface web
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# Validação de formato
# ---------------------------------------------------------------------------

@app.route("/api/validar", methods=["POST"])
def api_validar():
    dados = request.get_json(force=True) or {}
    resultado = validador.validar(
        cartao=dados.get("cartao", ""),
        cpf=dados.get("cpf", ""),
        validade=dados.get("validade", ""),
        cvv=dados.get("cvv", ""),
        valor_str=dados.get("valor", ""),
    )
    return jsonify(resultado)


# ---------------------------------------------------------------------------
# Gestão de transações (AFD)
# ---------------------------------------------------------------------------

@app.route("/api/transacao", methods=["POST"])
def api_criar_transacao():
    dados = request.get_json(force=True) or {}

    # Valida antes de criar
    resultado_val = validador.validar(
        cartao=dados.get("cartao", ""),
        cpf=dados.get("cpf", ""),
        validade=dados.get("validade", ""),
        cvv=dados.get("cvv", ""),
        valor_str=dados.get("valor", ""),
    )
    if not resultado_val["tudo_valido"]:
        return jsonify({
            "ok": False,
            "erro": "Dados inválidos — corrija os campos antes de criar a transação.",
            "campos": resultado_val["campos"],
        }), 400

    tx = repositorio.criar(
        valor=resultado_val["valor_float"],
        cartao_mascarado=resultado_val["cartao_mascarado"],
    )

    # Registra no AP automaticamente
    evento_ap = automato_ap.processar(resultado_val["valor_float"])

    return jsonify({
        "ok": True,
        "transacao": tx.to_dict(),
        "ap": automato_ap.to_dict(),
        "evento_ap": {
            "tipo":      evento_ap.tipo,
            "mensagem":  evento_ap.mensagem,
            "fraude":    evento_ap.fraude,
        },
    }), 201


@app.route("/api/transacao/<tx_id>", methods=["GET"])
def api_buscar_transacao(tx_id):
    tx = repositorio.buscar(tx_id)
    if not tx:
        return jsonify({"ok": False, "erro": f"Transação '{tx_id}' não encontrada."}), 404
    return jsonify({"ok": True, "transacao": tx.to_dict()})


@app.route("/api/transacao/<tx_id>/evento", methods=["POST"])
def api_disparar_evento(tx_id):
    tx = repositorio.buscar(tx_id)
    if not tx:
        return jsonify({"ok": False, "erro": f"Transação '{tx_id}' não encontrada."}), 404

    dados  = request.get_json(force=True) or {}
    evento = dados.get("evento", "").strip()
    if not evento:
        return jsonify({"ok": False, "erro": "Campo 'evento' é obrigatório."}), 400

    resultado = tx.disparar(evento)
    status    = 200 if resultado["ok"] else 400
    resultado["transacao"] = tx.to_dict()
    resultado["estatisticas"] = repositorio.estatisticas()
    return jsonify(resultado), status


@app.route("/api/transacoes", methods=["GET"])
def api_listar_transacoes():
    txs  = repositorio.listar()
    stat = repositorio.estatisticas()
    return jsonify({
        "ok":           True,
        "transacoes":   [t.to_dict() for t in txs],
        "estatisticas": stat,
    })


# ---------------------------------------------------------------------------
# Autômato com Pilha — Fraude
# ---------------------------------------------------------------------------

@app.route("/api/fraude/processar", methods=["POST"])
def api_fraude_processar():
    dados = request.get_json(force=True) or {}
    try:
        valor = float(str(dados.get("valor", 0)).replace(",", "."))
    except ValueError:
        return jsonify({"ok": False, "erro": "Valor inválido."}), 400

    evento = automato_ap.processar(valor)
    return jsonify({
        "ok":    True,
        "evento": {
            "tipo":          evento.tipo,
            "valor":         evento.valor,
            "estado_antes":  evento.estado_antes,
            "estado_depois": evento.estado_depois,
            "acao_pilha":    evento.acao_pilha,
            "tamanho_pilha": evento.tamanho_pilha,
            "fraude":        evento.fraude,
            "mensagem":      evento.mensagem,
            "timestamp":     evento.timestamp,
        },
        "ap": automato_ap.to_dict(),
    })


@app.route("/api/fraude/resetar", methods=["POST"])
def api_fraude_resetar():
    automato_ap.resetar()
    return jsonify({"ok": True, "ap": automato_ap.to_dict()})


@app.route("/api/fraude/estado", methods=["GET"])
def api_fraude_estado():
    return jsonify({"ok": True, "ap": automato_ap.to_dict()})


# ---------------------------------------------------------------------------
# Definição formal do AFD (para documentação / aba teórica)
# ---------------------------------------------------------------------------

@app.route("/api/afd/definicao", methods=["GET"])
def api_afd_definicao():
    return jsonify({
        "Q":      sorted(list({"q0","q1","q2","q3","q4","qN","qE","qS"})),
        "Sigma":  sorted(list({"autenticar","autorizar","capturar","liquidar","negar","expirar","estornar"})),
        "delta":  DELTA,
        "q0":     Q0,
        "F":      sorted(list(F)),
        "labels": STATE_LABEL,
        "tipos":  STATE_TYPE,
    })


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("\n" + "="*55)
    print("  Validador de Transações Financeiras")
    print("  Linguagens Formais, Autômatos e Computabilidade")
    print("="*55)
    print("  Acesse: http://localhost:5000")
    print("="*55 + "\n")
    app.run(debug=True, port=5000)
