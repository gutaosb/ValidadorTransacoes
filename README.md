# Validador de Transações Financeiras
## Projeto — Linguagens Formais, Autômatos e Computabilidade

---

## Modelos teóricos implementados

| Componente | Modelo | Justificativa |
|---|---|---|
| Validação de campos | Expressão Regular (Gramática Tipo 3) | Campos planos sem aninhamento |
| Ciclo de vida da transação | AFD — Autômato Finito Determinístico | Sequência determinística de eventos |
| Detecção de fraude (card testing) | AP — Autômato com Pilha | Requer contagem (não regular) |

---

## Instalação

### Pré-requisitos
- Python 3.10 ou superior
- pip

### Passos

```bash
# 1. Entre na pasta do projeto
cd validador_transacoes

# 2. (Opcional) Crie um ambiente virtual
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Inicie o servidor
python app.py
```

### Acesse no navegador
```
http://localhost:5000
```

---

## Estrutura do projeto

```
validador_transacoes/
├── app.py          → Servidor Flask + rotas da API REST
├── afd.py          → AFD: estados, δ, repositório de transações
├── ap.py           → AP: pilha, detecção de card testing
├── validador.py    → Expressões Regulares + Luhn + CPF
├── requirements.txt
├── README.md
└── templates/
    └── index.html  → Interface web completa
```

---

## API REST

| Método | Rota | Descrição |
|---|---|---|
| POST | /api/validar | Valida formato dos campos |
| POST | /api/transacao | Cria nova transação (AFD em q0) |
| GET | /api/transacao/\<id\> | Consulta estado atual |
| POST | /api/transacao/\<id\>/evento | Dispara evento no AFD |
| GET | /api/transacoes | Lista todas + estatísticas |
| POST | /api/fraude/processar | Processa valor no AP |
| POST | /api/fraude/resetar | Reseta o AP |
| GET | /api/fraude/estado | Estado atual do AP |
| GET | /api/afd/definicao | Definição formal M=(Q,Σ,δ,q₀,F) |

---

## Exemplo de uso via curl

```bash
# Criar transação
curl -X POST http://localhost:5000/api/transacao \
  -H "Content-Type: application/json" \
  -d '{"cartao":"4111 1111 1111 1111","cpf":"529.982.247-25","valor":"250,00","validade":"12/28","cvv":"123"}'

# Disparar evento no AFD
curl -X POST http://localhost:5000/api/transacao/TX0001/evento \
  -H "Content-Type: application/json" \
  -d '{"evento":"autenticar"}'

# Simular microtransação no AP
curl -X POST http://localhost:5000/api/fraude/processar \
  -H "Content-Type: application/json" \
  -d '{"valor": 12.00}'
```

---

## Definição formal do AFD

**M = (Q, Σ, δ, q₀, F)**

- **Q** = {q0, q1, q2, q3, q4, qN, qE, qS}
- **Σ** = {autenticar, autorizar, capturar, liquidar, negar, expirar, estornar}
- **q₀** = q0 (Iniciada)
- **F** = {q4} (Liquidada)

| δ | autenticar | autorizar | capturar | liquidar | negar | expirar | estornar |
|---|---|---|---|---|---|---|---|
| q0 | q1 | — | — | — | qN | — | — |
| q1 | — | q2 | — | — | qN | qE | — |
| q2 | — | — | q3 | — | qN | qE | — |
| q3 | — | — | — | q4 | — | — | qS |
| q4 | — | — | — | — | — | — | qS |
| qN | — | — | — | — | — | — | — |
| qE | — | — | — | — | — | — | — |
| qS | — | — | — | — | — | — | — |

---

## Cartões de teste

| Número | Luhn | Uso |
|---|---|---|
| 4111 1111 1111 1111 | ✓ Válido | Fluxo normal |
| 4111 1111 1111 1112 | ✗ Inválido | Teste de rejeição |

**CPF de teste:** `529.982.247-25`
