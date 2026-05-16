"""
afd.py — Autômato Finito Determinístico para ciclo de vida de transações financeiras.

Definição formal:  M = (Q, Sigma, delta, q0, F)
  Q     = conjunto finito de estados
  Sigma = alfabeto de eventos
  delta = função de transição  Q x Sigma -> Q
  q0    = estado inicial
  F     = conjunto de estados de aceitação
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


# ---------------------------------------------------------------------------
# Definição do autômato
# ---------------------------------------------------------------------------

Q = frozenset({
    "q0",   # Iniciada
    "q1",   # Autenticada
    "q2",   # Autorizada
    "q3",   # Capturada
    "q4",   # Liquidada  ← estado de aceitação
    "qN",   # Negada     ← estado de erro
    "qE",   # Expirada   ← estado de erro
    "qS",   # Estornada  ← estado de erro
})

SIGMA = frozenset({
    "autenticar",
    "autorizar",
    "capturar",
    "liquidar",
    "negar",
    "expirar",
    "estornar",
})

# delta: { estado_atual: { evento: estado_destino } }
DELTA: dict[str, dict[str, str]] = {
    "q0": {"autenticar": "q1", "negar": "qN"},
    "q1": {"autorizar": "q2", "negar": "qN", "expirar": "qE"},
    "q2": {"capturar": "q3",  "negar": "qN", "expirar": "qE"},
    "q3": {"liquidar": "q4",  "estornar": "qS"},
    "q4": {"estornar": "qS"},
    "qN": {},
    "qE": {},
    "qS": {},
}

Q0 = "q0"
F  = frozenset({"q4"})

# Mapeamentos de exibição
STATE_LABEL: dict[str, str] = {
    "q0": "Iniciada",
    "q1": "Autenticada",
    "q2": "Autorizada",
    "q3": "Capturada",
    "q4": "Liquidada",
    "qN": "Negada",
    "qE": "Expirada",
    "qS": "Estornada",
}

STATE_TYPE: dict[str, str] = {
    "q0": "initial",
    "q1": "normal",
    "q2": "normal",
    "q3": "normal",
    "q4": "accept",
    "qN": "error",
    "qE": "error",
    "qS": "error",
}


# ---------------------------------------------------------------------------
# Registro de uma transição
# ---------------------------------------------------------------------------

@dataclass
class Transition:
    evento:        str
    estado_origem: str
    estado_destino: str
    timestamp:     str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))


# ---------------------------------------------------------------------------
# Instância de transação (execução do AFD)
# ---------------------------------------------------------------------------

@dataclass
class Transacao:
    id:        str
    valor:     float
    cartao:    str           # últimos 4 dígitos (armazenados mascarados)
    estado:    str = field(default=Q0)
    historico: list[Transition] = field(default_factory=list)
    criada_em: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    # --- propriedades de conveniência ---

    @property
    def estado_label(self) -> str:
        return STATE_LABEL[self.estado]

    @property
    def estado_tipo(self) -> str:
        return STATE_TYPE[self.estado]

    @property
    def aceita(self) -> bool:
        return self.estado in F

    @property
    def terminal(self) -> bool:
        return not DELTA[self.estado]

    @property
    def eventos_disponiveis(self) -> list[str]:
        return list(DELTA[self.estado].keys())

    # --- função de transição ---

    def disparar(self, evento: str) -> dict:
        """
        Aplica delta(estado_atual, evento) -> estado_destino.
        Retorna dict com resultado da transição.
        """
        if evento not in SIGMA:
            return {
                "ok": False,
                "erro": f"Evento '{evento}' não pertence ao alfabeto Σ.",
                "estado": self.estado,
            }

        destinos = DELTA[self.estado]
        if evento not in destinos:
            return {
                "ok": False,
                "erro": (
                    f"δ({self.estado}, {evento}) não definida — "
                    f"transição inválida a partir de '{self.estado_label}'."
                ),
                "estado": self.estado,
            }

        origem = self.estado
        destino = destinos[evento]
        trans = Transition(evento=evento, estado_origem=origem, estado_destino=destino)
        self.historico.append(trans)
        self.estado = destino

        return {
            "ok": True,
            "transicao": f"δ({origem}, {evento}) → {destino}",
            "estado_anterior": origem,
            "estado_anterior_label": STATE_LABEL[origem],
            "estado": self.estado,
            "estado_label": self.estado_label,
            "aceita": self.aceita,
            "terminal": self.terminal,
            "timestamp": trans.timestamp,
        }

    def to_dict(self) -> dict:
        return {
            "id":                    self.id,
            "valor":                 self.valor,
            "cartao":                self.cartao,
            "estado":                self.estado,
            "estado_label":          self.estado_label,
            "estado_tipo":           self.estado_tipo,
            "aceita":                self.aceita,
            "terminal":              self.terminal,
            "eventos_disponiveis":   self.eventos_disponiveis,
            "criada_em":             self.criada_em,
            "historico": [
                {
                    "evento":          t.evento,
                    "de":              t.estado_origem,
                    "de_label":        STATE_LABEL[t.estado_origem],
                    "para":            t.estado_destino,
                    "para_label":      STATE_LABEL[t.estado_destino],
                    "timestamp":       t.timestamp,
                }
                for t in self.historico
            ],
        }


# ---------------------------------------------------------------------------
# Repositório em memória
# ---------------------------------------------------------------------------

class RepositorioTransacoes:
    """Gerencia todas as instâncias de Transacao em memória."""

    def __init__(self):
        self._dados: dict[str, Transacao] = {}
        self._contador = 0

    def criar(self, valor: float, cartao_mascarado: str) -> Transacao:
        self._contador += 1
        tx_id = f"TX{self._contador:04d}"
        tx = Transacao(id=tx_id, valor=valor, cartao=cartao_mascarado)
        self._dados[tx_id] = tx
        return tx

    def buscar(self, tx_id: str) -> Optional[Transacao]:
        return self._dados.get(tx_id)

    def listar(self) -> list[Transacao]:
        return list(self._dados.values())

    def estatisticas(self) -> dict:
        txs = self.listar()
        return {
            "total":      len(txs),
            "liquidadas": sum(1 for t in txs if t.estado == "q4"),
            "negadas":    sum(1 for t in txs if t.estado == "qN"),
            "expiradas":  sum(1 for t in txs if t.estado == "qE"),
            "estornadas": sum(1 for t in txs if t.estado == "qS"),
            "em_curso":   sum(1 for t in txs if not t.terminal),
        }
