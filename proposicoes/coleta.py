"""Coleta e tratamento dos dados (Etapa 1 da metodologia do TCC).

O fluxo é:
1. buscar na API as proposições do período (requests, via ClienteCamara);
2. buscar os detalhes e autores de cada uma, em paralelo;
3. limpar e padronizar tudo com pandas;
4. gravar no PostgreSQL, atualizando o que já existia.
"""
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import pandas as pd
from django.db import transaction
from django.utils import timezone

from .camara import ClienteCamara
from .models import Autoria, ClassificacaoTema, Deputado, Proposicao, Tema, Tramitacao

logger = logging.getLogger(__name__)

TIPOS_PADRAO = ["PL", "PLP", "PEC"]
LEGISLATURAS = [56, 57]  # 2019-2023 e 2023-2027


@dataclass
class ResultadoColeta:
    proposicoes: int = 0
    com_tema_oficial: int = 0
    autorias: int = 0
    erros: list = field(default_factory=list)


# --- Limpeza com pandas ---

def limpar_texto(serie):
    """Remove marcações HTML, quebras de linha, espaços repetidos e espaços nas pontas."""
    return (
        serie.fillna("")
        .astype(str)
        .str.replace(r"<[^>]+>", " ", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )


def id_da_uri(uri):
    """Extrai o id numérico do fim de uma URI da API (…/deputados/204541 → 204541)."""
    if not uri:
        return None
    achado = re.search(r"/(\d+)$", str(uri))
    return int(achado.group(1)) if achado else None


def tratar_proposicoes(detalhes):
    """Recebe a lista de detalhes vinda da API e devolve um DataFrame limpo."""
    if not detalhes:
        return pd.DataFrame()
    df = pd.json_normalize(detalhes, sep="_")
    colunas = {
        "id": "id",
        "siglaTipo": "sigla_tipo",
        "numero": "numero",
        "ano": "ano",
        "ementa": "ementa",
        "ementaDetalhada": "ementa_detalhada",
        "keywords": "keywords",
        "dataApresentacao": "data_apresentacao",
        "statusProposicao_descricaoSituacao": "situacao",
        "statusProposicao_siglaOrgao": "orgao_atual",
        "statusProposicao_descricaoTramitacao": "ultima_tramitacao",
        "statusProposicao_dataHora": "data_ultima_tramitacao",
        "urlInteiroTeor": "url_inteiro_teor",
    }
    for original in colunas:
        if original not in df.columns:
            df[original] = None
    df = df[list(colunas)].rename(columns=colunas)

    for coluna in ["ementa", "ementa_detalhada", "keywords", "situacao", "orgao_atual",
                   "ultima_tramitacao", "url_inteiro_teor", "sigla_tipo"]:
        df[coluna] = limpar_texto(df[coluna])

    df["data_apresentacao"] = pd.to_datetime(df["data_apresentacao"], errors="coerce").dt.date
    df["data_ultima_tramitacao"] = pd.to_datetime(df["data_ultima_tramitacao"], errors="coerce")
    df["numero"] = pd.to_numeric(df["numero"], errors="coerce")
    df["ano"] = pd.to_numeric(df["ano"], errors="coerce")

    # Descarta registros sem o mínimo necessário e duplicatas.
    df = df.dropna(subset=["id", "numero", "ano", "data_apresentacao"])
    df = df[df["ementa"] != ""]
    df = df.drop_duplicates(subset="id", keep="last")
    # Só aceita links http(s) para o texto completo (o link vai para um href na página).
    df.loc[~df["url_inteiro_teor"].str.match(r"^https?://"), "url_inteiro_teor"] = ""
    df["situacao"] = df["situacao"].str.slice(0, 200)
    df["ultima_tramitacao"] = df["ultima_tramitacao"].str.slice(0, 300)
    return df.astype({"id": int, "numero": int, "ano": int})


def tratar_autores(autores_por_proposicao):
    """Transforma {id_proposicao: [autores da API]} em um DataFrame limpo."""
    linhas = []
    for id_proposicao, autores in autores_por_proposicao.items():
        for autor in autores:
            linhas.append({
                "proposicao_id": id_proposicao,
                "nome": autor.get("nome"),
                "tipo": autor.get("tipo"),
                "deputado_id": id_da_uri(autor.get("uri")) if "/deputados/" in str(autor.get("uri")) else None,
                "ordem": autor.get("ordemAssinatura") or 1,
                "proponente": bool(autor.get("proponente")),
            })
    df = pd.DataFrame(linhas, columns=["proposicao_id", "nome", "tipo", "deputado_id", "ordem", "proponente"])
    if df.empty:
        return df
    df["nome"] = limpar_texto(df["nome"]).str.slice(0, 300)
    df["tipo"] = limpar_texto(df["tipo"]).str.slice(0, 100)
    df = df[df["nome"] != ""]
    return df.drop_duplicates(subset=["proposicao_id", "nome"])


# --- Coleta ---

class Coletor:
    def __init__(self, cliente=None, paralelismo=8):
        self.cliente = cliente or ClienteCamara()
        self.paralelismo = paralelismo

    def atualizar_temas(self):
        temas = [Tema(cod=int(t["cod"]), nome=t["nome"].strip()) for t in self.cliente.temas()]
        Tema.objects.bulk_create(temas, update_conflicts=True, unique_fields=["cod"], update_fields=["nome"])
        return len(temas)

    def atualizar_deputados(self):
        vistos = {}
        for legislatura in LEGISLATURAS:
            for d in self.cliente.deputados(legislatura):
                vistos[d["id"]] = Deputado(
                    id=d["id"], nome=d.get("nome", "").strip(), sigla_partido=d.get("siglaPartido") or "",
                    sigla_uf=d.get("siglaUf") or "", url_foto=d.get("urlFoto") or "",
                )
        Deputado.objects.bulk_create(
            vistos.values(), update_conflicts=True, unique_fields=["id"],
            update_fields=["nome", "sigla_partido", "sigla_uf", "url_foto"],
        )
        return len(vistos)

    def _detalhar(self, id_proposicao):
        try:
            return id_proposicao, self.cliente.proposicao(id_proposicao), self.cliente.autores(id_proposicao), None
        except Exception as erro:  # um erro isolado não deve parar a coleta inteira
            return id_proposicao, None, [], str(erro)

    def coletar(self, inicio, fim, tipos=None, progresso=None):
        tipos = tipos or TIPOS_PADRAO
        resultado = ResultadoColeta()
        if not Tema.objects.exists():
            self.atualizar_temas()

        lista = self.cliente.proposicoes(inicio, fim, tipos)
        ids = sorted({p["id"] for p in lista})
        if progresso:
            progresso(f"{len(ids)} proposições encontradas na API. Buscando detalhes…")

        detalhes, autores = [], {}
        with ThreadPoolExecutor(max_workers=self.paralelismo) as executor:
            for n, (id_prop, detalhe, autores_prop, erro) in enumerate(executor.map(self._detalhar, ids), 1):
                if erro or not detalhe:
                    resultado.erros.append(f"{id_prop}: {erro or 'sem dados'}")
                    continue
                detalhes.append(detalhe)
                autores[id_prop] = autores_prop
                if progresso and n % 200 == 0:
                    progresso(f"  {n}/{len(ids)}")

        # Temas oficiais: uma consulta por tema é bem mais barata que uma por proposição.
        temas_por_proposicao = {}
        for tema in Tema.objects.all():
            for p in self.cliente.proposicoes(inicio, fim, tipos, cod_tema=tema.cod):
                temas_por_proposicao.setdefault(p["id"], set()).add(tema.cod)

        df_prop = tratar_proposicoes(detalhes)
        df_autores = tratar_autores(autores)
        self._gravar(df_prop, df_autores, temas_por_proposicao, resultado)
        return resultado

    def _gravar(self, df_prop, df_autores, temas_por_proposicao, resultado):
        if df_prop.empty:
            return
        registros = []
        for linha in df_prop.to_dict("records"):
            data_tram = linha["data_ultima_tramitacao"]
            linha["data_ultima_tramitacao"] = (
                None if pd.isna(data_tram) else timezone.make_aware(data_tram.to_pydatetime())
            )
            registros.append(Proposicao(**linha))

        ids = [p.id for p in registros]
        deputados_existentes = set(Deputado.objects.values_list("id", flat=True))

        with transaction.atomic():
            Proposicao.objects.bulk_create(
                registros, update_conflicts=True, unique_fields=["id"],
                update_fields=[c for c in df_prop.columns if c != "id"] + ["atualizado_em"],
            )
            resultado.proposicoes = len(registros)

            # Autores: apaga e recria, pois a lista pode mudar na API.
            Autoria.objects.filter(proposicao_id__in=ids).delete()
            autorias = []
            for a in df_autores.to_dict("records"):
                dep = a["deputado_id"]
                dep = int(dep) if dep and not pd.isna(dep) and int(dep) in deputados_existentes else None
                autorias.append(Autoria(
                    proposicao_id=a["proposicao_id"], nome=a["nome"], tipo=a["tipo"],
                    deputado_id=dep, ordem=int(a["ordem"]), proponente=a["proponente"],
                ))
            Autoria.objects.bulk_create(autorias)
            resultado.autorias = len(autorias)

            # Temas oficiais substituem os da Câmara; os do PLN ficam para quem não tem tema oficial.
            ClassificacaoTema.objects.filter(proposicao_id__in=ids, origem=ClassificacaoTema.ORIGEM_CAMARA).delete()
            com_tema = [i for i in ids if i in temas_por_proposicao]
            ClassificacaoTema.objects.filter(proposicao_id__in=com_tema).delete()
            ClassificacaoTema.objects.bulk_create([
                ClassificacaoTema(proposicao_id=i, tema_id=cod, origem=ClassificacaoTema.ORIGEM_CAMARA)
                for i in com_tema for cod in temas_por_proposicao[i]
            ])
            resultado.com_tema_oficial = len(com_tema)


def atualizar_tramitacoes(proposicao, cliente=None):
    """Busca o histórico de tramitação de uma proposição e grava no banco."""
    cliente = cliente or ClienteCamara()
    dados = cliente.tramitacoes(proposicao.id)
    if not dados:
        return 0
    df = pd.DataFrame(dados)
    for coluna in ["sequencia", "dataHora", "siglaOrgao", "descricaoTramitacao", "descricaoSituacao", "despacho"]:
        if coluna not in df.columns:
            df[coluna] = None
    for coluna in ["siglaOrgao", "descricaoTramitacao", "descricaoSituacao", "despacho"]:
        df[coluna] = limpar_texto(df[coluna])
    df["dataHora"] = pd.to_datetime(df["dataHora"], errors="coerce")
    df = df.dropna(subset=["sequencia"]).drop_duplicates(subset="sequencia", keep="last")

    itens = [
        Tramitacao(
            proposicao=proposicao,
            sequencia=int(t["sequencia"]),
            data_hora=None if pd.isna(t["dataHora"]) else timezone.make_aware(t["dataHora"].to_pydatetime()),
            sigla_orgao=t["siglaOrgao"][:50],
            descricao=t["descricaoTramitacao"][:300],
            situacao=t["descricaoSituacao"][:200],
            despacho=t["despacho"],
        )
        for t in df.to_dict("records")
    ]
    with transaction.atomic():
        Tramitacao.objects.filter(proposicao=proposicao).delete()
        Tramitacao.objects.bulk_create(itens)
    return len(itens)
