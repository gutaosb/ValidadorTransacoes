"""
validador.py — Validação de dados de entrada via Gramática Regular (Expressões Regulares).

Justificativa teórica:
  Os campos de uma transação financeira são strings PLANAS sem aninhamento nem
  recursão — pertencem à classe das linguagens regulares (Tipo 3 de Chomsky).
  Portanto, autômatos finitos (via ER) são suficientes e mais eficientes do que
  gramáticas livres de contexto ou Máquinas de Turing para esta validação.

Campos validados:
  • Número do cartão  → ER + Algoritmo de Luhn
  • CPF               → ER + verificação dos dois dígitos verificadores
  • Validade (MM/AA)  → ER + verificação de data futura
  • CVV               → ER simples
  • Valor monetário   → ER simples
"""

import re
from dataclasses import dataclass
from datetime import date


# ---------------------------------------------------------------------------
# Expressões regulares (cada uma equivale a um AFD de reconhecimento)
# ---------------------------------------------------------------------------

RE_CARTAO   = re.compile(r"^\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}$")
RE_CPF      = re.compile(r"^\d{3}\.\d{3}\.\d{3}-\d{2}$")
RE_VALIDADE = re.compile(r"^(0[1-9]|1[0-2])/(\d{2})$")
RE_CVV      = re.compile(r"^\d{3,4}$")
RE_VALOR    = re.compile(r"^\d{1,10}([,\.]\d{2})?$")


# ---------------------------------------------------------------------------
# Resultado de uma validação individual
# ---------------------------------------------------------------------------

@dataclass
class ResultadoCampo:
    campo:    str
    valor:    str
    valido:   bool
    mensagem: str


# ---------------------------------------------------------------------------
# Algoritmo de Luhn
# ---------------------------------------------------------------------------

def luhn(numero: str) -> bool:
    """
    Verifica o dígito verificador de cartões de crédito (ISO/IEC 7812-1).
    Complexidade: O(n) — percorremos os dígitos uma vez da direita para esquerda.
    """
    digitos = [int(d) for d in numero if d.isdigit()]
    if len(digitos) != 16:
        return False
    soma = 0
    for i, d in enumerate(reversed(digitos)):
        if i % 2 == 1:      # posições ímpares (da direita)
            d *= 2
            if d > 9:
                d -= 9
        soma += d
    return soma % 10 == 0


# ---------------------------------------------------------------------------
# Verificação de CPF (dígitos verificadores)
# ---------------------------------------------------------------------------

def cpf_valido(cpf: str) -> bool:
    """
    Valida o CPF usando o algoritmo dos dígitos verificadores (Receita Federal).
    Etapa 1: validação de formato pela ER.
    Etapa 2: verificação aritmética dos dois dígitos verificadores.
    """
    if not RE_CPF.match(cpf):
        return False
    nums = [int(c) for c in cpf if c.isdigit()]
    if len(set(nums)) == 1:          # CPFs como 111.111.111-11 são inválidos
        return False

    # Primeiro dígito verificador
    soma = sum(n * (10 - i) for i, n in enumerate(nums[:9]))
    r = 11 - (soma % 11)
    d1 = 0 if r >= 10 else r
    if d1 != nums[9]:
        return False

    # Segundo dígito verificador
    soma = sum(n * (11 - i) for i, n in enumerate(nums[:10]))
    r = 11 - (soma % 11)
    d2 = 0 if r >= 10 else r
    return d2 == nums[10]


# ---------------------------------------------------------------------------
# Verificação de validade do cartão
# ---------------------------------------------------------------------------

def validade_valida(exp: str) -> bool:
    """
    Valida o campo de validade MM/AA.
    O cartão é considerado válido até o último dia do mês de expiração.
    """
    m = RE_VALIDADE.match(exp)
    if not m:
        return False
    mes, ano_2d = int(m.group(1)), int(m.group(2))
    ano = 2000 + ano_2d
    hoje = date.today()
    # O cartão expira no fim do mês indicado
    return date(ano, mes, 1) >= date(hoje.year, hoje.month, 1)


# ---------------------------------------------------------------------------
# Validação do valor monetário
# ---------------------------------------------------------------------------

def valor_para_float(valor_str: str) -> float | None:
    """Converte string '1.250,99' ou '1250.99' para float. Retorna None se inválido."""
    if not RE_VALOR.match(valor_str):
        return None
    normalizado = valor_str.replace(".", "").replace(",", ".")
    try:
        v = float(normalizado)
        return v if 0 < v < 1_000_000 else None
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Validador principal
# ---------------------------------------------------------------------------

class ValidadorTransacao:
    """
    Orquestra a validação de todos os campos de uma transação.
    Cada campo é validado por uma ER (Gramática Regular, Tipo 3).
    """

    def validar(
        self,
        cartao:    str,
        cpf:       str,
        validade:  str,
        cvv:       str,
        valor_str: str,
    ) -> dict:
        """
        Retorna dict com resultado de cada campo e flag geral `tudo_valido`.
        """
        num_cartao = cartao.replace(" ", "").replace("-", "")

        resultados: list[ResultadoCampo] = [
            self._validar_formato_cartao(cartao, num_cartao),
            self._validar_luhn(cartao, num_cartao),
            self._validar_cpf(cpf),
            self._validar_validade(validade),
            self._validar_cvv(cvv),
            self._validar_valor(valor_str),
        ]

        tudo_valido = all(r.valido for r in resultados)
        valor_float = valor_para_float(valor_str)
        cartao_mascarado = f"**** **** **** {num_cartao[-4:]}" if len(num_cartao) >= 4 else "****"

        return {
            "tudo_valido":       tudo_valido,
            "campos":            [r.__dict__ for r in resultados],
            "valor_float":       valor_float,
            "cartao_mascarado":  cartao_mascarado,
        }

    # --- validações individuais ---

    def _validar_formato_cartao(self, cartao: str, num: str) -> ResultadoCampo:
        ok = bool(RE_CARTAO.match(cartao)) and len(num) == 16
        return ResultadoCampo(
            campo="Formato do cartão (ER)",
            valor=cartao,
            valido=ok,
            mensagem="✓ 16 dígitos reconhecidos" if ok else "✗ Use o formato XXXX XXXX XXXX XXXX",
        )

    def _validar_luhn(self, cartao: str, num: str) -> ResultadoCampo:
        ok = luhn(num)
        return ResultadoCampo(
            campo="Algoritmo de Luhn",
            valor="(verificação aritmética)",
            valido=ok,
            mensagem="✓ Dígito verificador válido" if ok else "✗ Dígito verificador inválido — número de cartão incorreto",
        )

    def _validar_cpf(self, cpf: str) -> ResultadoCampo:
        ok = cpf_valido(cpf)
        return ResultadoCampo(
            campo="CPF (formato + dígitos verificadores)",
            valor=cpf,
            valido=ok,
            mensagem="✓ CPF válido" if ok else "✗ CPF inválido — verifique os dígitos",
        )

    def _validar_validade(self, validade: str) -> ResultadoCampo:
        ok = validade_valida(validade)
        return ResultadoCampo(
            campo="Validade (MM/AA, ≥ mês atual)",
            valor=validade,
            valido=ok,
            mensagem="✓ Cartão dentro da validade" if ok else "✗ Cartão expirado ou formato inválido",
        )

    def _validar_cvv(self, cvv: str) -> ResultadoCampo:
        ok = bool(RE_CVV.match(cvv))
        return ResultadoCampo(
            campo="CVV (3–4 dígitos)",
            valor=cvv,
            valido=ok,
            mensagem="✓ CVV válido" if ok else "✗ CVV deve ter 3 ou 4 dígitos",
        )

    def _validar_valor(self, valor_str: str) -> ResultadoCampo:
        v = valor_para_float(valor_str)
        ok = v is not None
        return ResultadoCampo(
            campo="Valor monetário (R$)",
            valor=valor_str,
            valido=ok,
            mensagem=f"✓ R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if ok else "✗ Valor inválido",
        )
