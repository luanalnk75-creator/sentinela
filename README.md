# Sentinela

Sistema web que facilita o acesso à informação legislativa: busca as proposições da Câmara dos Deputados na API de Dados Abertos, organiza por tema e mostra em linguagem simples o que está sendo discutido e em que pé está cada proposta.

Desenvolvido como Trabalho de Conclusão de Curso em Sistemas de Informação (UniFacisa), com o título *Facilitando o acesso à informação legislativa: uso de dados abertos para análise e transparência das proposições legislativas para a população*.

## O que o sistema faz

- **Painel**: quantas proposições foram apresentadas no período, temas mais frequentes, andamento e deputados que mais apresentaram. Os gráficos são clicáveis e levam à lista filtrada.
- **Lista de proposições**: busca por palavra (entende plurais e variações, como "escola" encontrando "escolar") ou por número (`PL 1234/2025`), com filtros por período, tema, tipo, andamento e estado do autor.
- **Página da proposição**: ementa, temas, autores, etapa atual explicada em linguagem simples, histórico de tramitação e links para o texto completo.
- **Deputados por estado**: quantas proposições cada deputado federal apresentou (a Paraíba vem selecionada).
- **Como funciona**: explica o sistema e mostra as métricas do classificador de temas.

## Tecnologias

| Camada | Tecnologia |
| --- | --- |
| Linguagem | Python 3.12+ |
| Framework web | Django |
| Banco de dados | PostgreSQL (com busca textual em português) |
| Coleta | `requests`, consumindo a API REST da Câmara |
| Tratamento | `pandas` |
| PLN e aprendizado de máquina | `scikit-learn` (TF-IDF + regressão logística) |
| Interface | Templates do Django, HTML, CSS e Chart.js |

## Como rodar

Pré-requisitos: Python 3.12 ou mais novo e PostgreSQL instalados.

1. Crie o banco e o usuário no PostgreSQL:
   ```sql
   CREATE USER sentinela WITH PASSWORD 'sentinela' CREATEDB;
   CREATE DATABASE sentinela OWNER sentinela;
   ```
2. Crie o ambiente virtual e instale as dependências:
   ```bash
   python -m venv .venv
   source .venv/bin/activate      # no Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Copie `.env.example` para `.env` e ajuste se o seu banco tiver outra senha.
4. Crie as tabelas:
   ```bash
   python manage.py migrate
   ```
5. Colete as proposições (exemplo: um ano). Demora alguns minutos, porque são milhares de consultas à API:
   ```bash
   python manage.py coletar --inicio 2025-11-01 --fim 2026-10-31
   ```
6. Treine o classificador de temas (mostra as métricas e classifica as proposições sem tema oficial):
   ```bash
   python manage.py treinar_classificador
   ```
7. Rode o servidor e abra http://localhost:8000:
   ```bash
   python manage.py runserver
   ```

Para rodar os testes automatizados: `python manage.py test`. Para a verificação de estilo, instale `requirements-dev.txt` e rode `ruff check .`. Os dois rodam sozinhos no GitHub a cada PR.

Para contribuir (nomes de branch, fluxo de PR), veja o [CONTRIBUTING.md](CONTRIBUTING.md).

## Como o código está organizado

Cada arquivo corresponde a uma etapa da metodologia do TCC.

```
config/                  configurações do Django (banco, apps, idioma)
proposicoes/
  camara.py              cliente da API da Câmara: requisições, paginação e novas tentativas
  coleta.py              Etapa 1: coleta, limpeza com pandas e gravação no PostgreSQL
  situacao.py            traduz as ~100 situações oficiais em 6 etapas simples
  pln/texto.py           pré-processamento: minúsculas, acentos, tokenização, stopwords
  pln/classificador.py   modelo de temas: TF-IDF + regressão logística, treino e métricas
  pln/servico.py         liga o modelo ao banco: treina com temas oficiais, aplica nos demais
  filtros.py             filtros e busca usados pelo painel e pela lista
  views.py               Etapa 2: as páginas do sistema
  templates/             HTML das páginas
  management/commands/   comandos `coletar` e `treinar_classificador`
  tests/                 testes automatizados (com uma API falsa, sem depender da internet)
static/                  CSS e Chart.js
```

## Decisões importantes

- **Ids da Câmara como chave primária.** Coletar o mesmo período de novo atualiza os registros em vez de duplicar.
- **Temas oficiais primeiro.** A Câmara já marca o tema da maioria das proposições, e esse dado tem prioridade. O classificador aprende com esses exemplos e só sugere tema para quem não tem. As sugestões aparecem com borda tracejada para o usuário saber que vieram da classificação automática.
- **Avaliação honesta do modelo.** O classificador é treinado com 80% das proposições com tema oficial e testado com os 20% que ele não viu. As métricas ficam na página "Como funciona".
- **Histórico sob demanda.** As tramitações são buscadas na primeira vez que alguém abre a proposição e ficam guardadas no banco.
- **Funciona sem internet na apresentação.** Depois da coleta, o painel, a lista e a busca usam só o banco local. O Chart.js está incluído no projeto, sem depender de CDN.

## Fonte dos dados

[API de Dados Abertos da Câmara dos Deputados](https://dadosabertos.camara.leg.br/swagger/api.html). Os dados são públicos, conforme a Lei de Acesso à Informação (Lei nº 12.527/2011).
