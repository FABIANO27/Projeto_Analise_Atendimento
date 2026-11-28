# Painel de Atendimento · Instituto Ubuntu

Painel interativo para análise de agendamentos, consultas e produção de uma clínica médica, construído em Python com Streamlit e Plotly.

## Funcionalidades

- **Início:** visão geral e download da base fictícia.
- **Dashboard:** indicadores de produção, comparecimento, absenteísmo, taxa de ocupação, tempos médios de agendamento, espera e consulta, canal de agendamento e desempenho por médico. Filtros por mês e especialidade.
- **Carga:** envio de arquivos CSV, Excel (.xlsx/.xls) e PDF com tabelas.
- **Padronizador:** converte o arquivo ativo para a estrutura tabular usada pelo dashboard, com download em CSV e Excel.
- **Relacionamento:** associa as colunas do seu arquivo aos campos do painel (com sugestão automática pelo nome).

A base fictícia (15 mil atendimentos) já vem carregada ao iniciar.

## Estrutura

```
├── app.py                 # aplicação principal (abas, carga, padronização)
├── painel_modelo.py       # dashboard em layout de grade
├── iniciar_painel.py      # inicia o painel e exibe os links de acesso
├── requirements.txt       # dependências
├── LICENSE                # licença MIT (acesso livre)
└── README.md
```

## Instalação

Requer Python 3.9 ou superior.

```bash
git clone https://github.com/<seu-usuario>/instituto-ubuntu-painel.git
cd instituto-ubuntu-painel
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Execução

```bash
python iniciar_painel.py
```

O terminal mostra os links de acesso (local e na rede). O navegador abre automaticamente em `http://localhost:8501`.

Alternativamente, sem o launcher:

```bash
streamlit run app.py
```

### Link público (opcional)

Para gerar um link acessível pela internet via ngrok:

```bash
pip install pyngrok
export NGROK_AUTHTOKEN=seu_token     # Windows PowerShell: $env:NGROK_AUTHTOKEN="seu_token"
python iniciar_painel.py
```

## Premissas dos indicadores

- **Absenteísmo** = faltas ÷ (agendados − cancelados).
- **Taxa de ocupação** = atendimentos não cancelados ÷ (médicos × dias úteis × 8 horários por médico/dia). O valor `CAP_DIARIA` pode ser ajustado em `app.py` e `painel_modelo.py`.
- **Tempo de agendamento** = data do agendamento − data da solicitação.
- **Tempo de espera** = data da consulta − data do agendamento.

## Dados

A base é totalmente fictícia e gerada automaticamente. Nenhum dado real de paciente está incluído. Antes de usar dados reais, proteja o acesso ao painel e avalie as exigências da LGPD para dados de saúde.

## Licença

Acesso livre. Produzido por **Fabiano Antunes Gomes (FAnttunnes)**.

Este projeto está sob a licença MIT. Consulte o arquivo [LICENSE](LICENSE).
