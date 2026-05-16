"""
ap.py — Autômato com Pilha (Pushdown Automaton) para detecção de fraude.

Padrão detectado: card testing
  Atacantes realizam N microtransações (< R$ 50) para testar se o cartão está
  ativo, seguidas de uma macrotransação (> R$ 1.000) para maximizar o dano.

Justificativa teórica:
  Um AFD simples NÃO consegue detectar esse padrão porque precisaria CONTAR as
  microtransações — e pelo Lema do Bombeamento, linguagens de contagem não são
  regulares. O AP usa a PILHA como memória auxiliar para acumular as micro-
  transações, tornando o padrão detectável. Isso situa o problema na classe das
  linguagens livres de contexto (Tipo 2 de Chomsky).

Definição formal:
  M_AP = (Q, Σ, Γ, δ, q0, Z0, F)
    Q  = {s0, s1, s_fraude}
    Σ  = {micro, normal, macro}   ← eventos de entrada
    Γ  = {Z0, μ}                  ← alfabeto da pilha
    q0 = s0
    Z0 = símbolo inicial da pilha
    F  = ∅  (aceitação por estado vazio da pilha não se aplica aqui —
             usamos detecção de padrão em vez de aceitação clássica)

Transições relevantes:
  δ(s0, micro, Z0) = (s1, μZ0)    ← primeira micro: empilha μ
  δ(s1, micro, μ)  = (s1, μμ)     ← mais micros: empilha μ
  δ(s1, macro, μ)  com |pilha|≥N  → s_fraude  (padrão detectado)
  δ(s*, macro, Z0) = (s0, Z0)     ← macro sem padrão: limpa
  δ(s*, normal, *) = (s*, *)      ← normais não alteram estado
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


# ---------------------------------------------------------------------------
# Constantes do autômato
# ---------------------------------------------------------------------------

LIMIAR_MICRO  = 50.00      # abaixo disso → microtransação
LIMIAR_MACRO  = 1_000.00   # acima disso  → macrotransação
LIMIAR_FRAUDE = 3           # N micros antes de 1 macro dispara alerta


SIMBOLO_MICRO = "μ"        # símbolo empilhado a cada microtransação
SIMBOLO_FUNDO = "Z₀"       # marcador de fundo da pilha


# ---------------------------------------------------------------------------
# Classificação de transação
# ---------------------------------------------------------------------------

def classificar(valor: float) -> str:
    if valor < LIMIAR_MICRO:
        return "micro"
    if valor > LIMIAR_MACRO:
        return "macro"
    return "normal"


# ---------------------------------------------------------------------------
# Log de evento do AP
# ---------------------------------------------------------------------------

@dataclass
class EventoAP:
    tipo:            str    # micro | normal | macro
    valor:           float
    estado_antes:    str
    estado_depois:   str
    acao_pilha:      str    # push | pop_all | noop
    tamanho_pilha:   int
    fraude:          bool
    timestamp:       str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    mensagem:        str = ""


# ---------------------------------------------------------------------------
# Autômato com Pilha
# ---------------------------------------------------------------------------

class AutomatoPilha:
    """
    Implementação explícita do PDA para detecção de card testing.
    A pilha Γ usa uma lista Python: topo = índice -1.
    """

    def __init__(self):
        self.estado:   str        = "s0"
        self.pilha:    list[str]  = [SIMBOLO_FUNDO]   # Z0 no fundo
        self.historico: list[EventoAP] = []
        self.total_alertas: int   = 0

    # --- interface pública ---

    @property
    def estado_label(self) -> str:
        labels = {
            "s0":       "Monitorando",
            "s1":       f"Suspeito ({len(self.pilha) - 1} micro{'s' if len(self.pilha)-1!=1 else ''})",
            "s_fraude": "FRAUDE DETECTADA",
        }
        return labels.get(self.estado, self.estado)

    @property
    def nivel_alerta(self) -> str:
        micros = len(self.pilha) - 1
        if self.estado == "s_fraude":
            return "fraude"
        if self.estado == "s1" and micros >= LIMIAR_FRAUDE:
            return "perigo"
        if self.estado == "s1":
            return "aviso"
        return "normal"

    def processar(self, valor: float) -> EventoAP:
        """
        Função de transição do AP: δ(estado, tipo, topo_pilha) → (estado', operação_pilha)
        """
        tipo     = classificar(valor)
        antes    = self.estado
        fraude   = False
        acao     = "noop"
        mensagem = ""

        if tipo == "micro":
            # Empilha μ independente do estado atual
            self.pilha.append(SIMBOLO_MICRO)
            acao = "push"
            if self.estado == "s0":
                self.estado = "s1"
            # s1 permanece em s1 acumulando
            mensagem = (
                f"Push μ: microtransação R$ {valor:.2f} empilhada. "
                f"Pilha: {self._repr_pilha()}"
            )
            if len(self.pilha) - 1 >= LIMIAR_FRAUDE:
                mensagem += f" — {len(self.pilha)-1} micros acumuladas, aguardando macrotransação."

        elif tipo == "macro":
            micros_acumulados = len(self.pilha) - 1   # exclui Z0
            if self.estado == "s1" and micros_acumulados >= LIMIAR_FRAUDE:
                # PADRÃO DETECTADO
                fraude = True
                self.total_alertas += 1
                self.estado = "s_fraude"
                acao = "pop_all"
                mensagem = (
                    f"🚨 FRAUDE — δ(s1, macro, μ) → s_fraude. "
                    f"Padrão card testing: {micros_acumulados} micros + macro R$ {valor:.2f}"
                )
                self.pilha = [SIMBOLO_FUNDO]   # esvazia pilha
            else:
                # Macro legítima: esvazia pilha e volta ao início
                self.pilha = [SIMBOLO_FUNDO]
                self.estado = "s0"
                acao = "pop_all"
                mensagem = (
                    f"Macrotransação R$ {valor:.2f} — sem padrão suspeito. "
                    f"Pilha esvaziada, AP retorna a s0."
                )

        else:  # normal
            mensagem = (
                f"Transação normal R$ {valor:.2f} — estado e pilha inalterados. "
                f"Pilha: {self._repr_pilha()}"
            )

        evento = EventoAP(
            tipo=tipo,
            valor=valor,
            estado_antes=antes,
            estado_depois=self.estado,
            acao_pilha=acao,
            tamanho_pilha=len(self.pilha) - 1,   # sem contar Z0
            fraude=fraude,
            mensagem=mensagem,
        )
        self.historico.append(evento)
        return evento

    def resetar(self):
        self.estado = "s0"
        self.pilha  = [SIMBOLO_FUNDO]

    def to_dict(self) -> dict:
        return {
            "estado":          self.estado,
            "estado_label":    self.estado_label,
            "nivel_alerta":    self.nivel_alerta,
            "pilha":           list(reversed(self.pilha)),   # topo primeiro
            "micros_na_pilha": len(self.pilha) - 1,
            "limiar":          LIMIAR_FRAUDE,
            "total_alertas":   self.total_alertas,
            "historico": [
                {
                    "tipo":          e.tipo,
                    "valor":         e.valor,
                    "estado_antes":  e.estado_antes,
                    "estado_depois": e.estado_depois,
                    "acao_pilha":    e.acao_pilha,
                    "tamanho_pilha": e.tamanho_pilha,
                    "fraude":        e.fraude,
                    "timestamp":     e.timestamp,
                    "mensagem":      e.mensagem,
                }
                for e in self.historico
            ],
        }

    # --- helpers ---

    def _repr_pilha(self) -> str:
        return "[" + ", ".join(reversed(self.pilha)) + "]"
