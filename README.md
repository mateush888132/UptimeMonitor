# UptimeMonitor

Monitor de disponibilidade e tempo de resposta para sites e APIs, desenvolvido em **Python, Flask e SQLite** com foco em boas práticas de **QA e Suporte**.

O projeto diferencia falhas reais de instabilidades momentâneas (como o *cold start* de aplicações no plano gratuito do Render), exige confirmação antes de disparar alerta de queda e conta com **17 testes automatizados com Pytest** e **CI no GitHub Actions**.

## Funcionalidades

- Cadastro e exclusão de monitores (nome e URL com validação de `http://` / `https://`)
- Checagem manual (individual ou em lote) e **checagem automática em segundo plano**
- Classificação em **4 estados**:
  - `No ar` (`2xx`/`3xx` dentro do limite de tempo)
  - `Lento / Acordando` (`2xx`/`3xx` acima de `3000ms` ou recuperado na 2ª tentativa)
  - `Erro 4xx` (erro do cliente, sem nova tentativa)
  - `Fora do ar` (`5xx`, timeout ou erro de conexão **confirmado** após nova tentativa)
- Histórico de checagens salvo em SQLite (status, código HTTP, tempo em ms, motivo e data UTC)
- Cálculo de **uptime %** (considerando `up` e `slow` como online)
- Painel web com atualização automática a cada 30s e **gráfico de tempo de resposta** (Chart.js)
- Alertas registrados no painel **apenas na mudança de estado** (exige 2 falhas seguidas antes de alertar queda e dispara retorno ao recuperar)

## Capturas de tela

> Adicione aqui os prints do painel principal e da página de detalhes com o gráfico.

- Painel principal: `docs/painel.png`
- Detalhes e gráfico: `docs/detalhes.png`

## Tecnologias

- **Backend:** Python, Flask, Requests, Gunicorn
- **Banco de dados:** SQLite
- **Frontend:** HTML, CSS, Jinja2, Chart.js
- **Testes e CI:** Pytest, `unittest.mock`, GitHub Actions

## Como rodar localmente

```bash
git clone [https://github.com/mateush888132/UptimeMonitor.git](https://github.com/mateush888132/UptimeMonitor.git)
cd UptimeMonitor

python -m venv venv
venv\Scripts\activate

pip install -r requirements.txt
python app.py
```

Acesse `http://127.0.0.1:5000` no navegador.

### Variáveis de ambiente opcionais

- `DB_PATH`: caminho do arquivo SQLite (padrão: `uptime.db`)
- `CHECK_INTERVAL_SECONDS`: intervalo da checagem automática (padrão: `60`)
- `ENABLE_SCHEDULER`: `1` para ativar ou `0` para desativar a checagem automática (padrão: `1`)

## Como rodar os testes

```bash
python -m pytest -v
```

Os testes usam banco SQLite temporário (`tmp_path`) e *mocks* de rede (`monkeypatch`), cobrindo:

- Checagem de resposta rápida (`200`), lenta (`slow`), erro do cliente (`404`), recuperação na 2ª tentativa, `500` confirmado e erro de conexão
- Regra de alerta somente na mudança de estado após 2 falhas seguidas
- Cálculo de uptime % (incluindo monitor sem checagens)
- Rotas Flask (listagem, cadastro válido/inválido, `404` em monitor inexistente, checagem e exclusão)

## O que aprendi

- **Prevenção de falsos positivos:** modelar estados separados (`slow` vs. `down`) e usar *retry* antes de confirmar queda para lidar com *cold start* em hospedagens gratuitas.
- **Testabilidade:** isolar a regra de negócio (`checker.py`) e a camada de dados (`database.py`) do Flask (`app.py`) usando *Application Factory* (`create_app`) e `db_path` injetável.
- **Testes sem depender de rede:** usar `monkeypatch` em `requests.get` e `time.monotonic()` para simular latência, timeout e erros HTTP em milissegundos.
- **SQLite na prática:** ativar `PRAGMA foreign_keys = ON` com `ON DELETE CASCADE` para manter o banco limpo ao excluir monitores.