"""Traduz a situação de tramitação da Câmara para uma linguagem simples.

A Câmara usa quase cem nomes de situação diferentes ("Aguardando Designação
de Relator(a)", "Pronta para Pauta"...). Para o cidadão, o que importa é em
qual grande etapa a proposta está. Por isso agrupamos as situações em seis
etapas, cada uma com uma explicação curta.
"""
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Etapa:
    codigo: str
    rotulo: str
    explicacao: str


INICIO = Etapa("inicio", "Chegou à Câmara", "A proposta foi apresentada e aguarda os primeiros encaminhamentos.")
ANALISE = Etapa("analise", "Em análise", "A proposta está sendo estudada nas comissões, que emitem pareceres.")
VOTACAO = Etapa("votacao", "Pronta para votação", "A proposta já pode entrar na pauta de votação.")
FORA = Etapa("fora", "Saiu da Câmara", "A Câmara terminou sua parte: a proposta seguiu para o Senado, a sanção ou a promulgação.")
APROVADA = Etapa("aprovada", "Virou lei", "A proposta foi aprovada e transformada em norma jurídica.")
ENCERRADA = Etapa("encerrada", "Encerrada", "A proposta foi arquivada, retirada, rejeitada ou perdeu o efeito.")
DESCONHECIDA = Etapa("outra", "Outra situação", "Situação específica do processo legislativo.")

ETAPAS = [INICIO, ANALISE, VOTACAO, FORA, APROVADA, ENCERRADA, DESCONHECIDA]

# A ordem importa: a primeira regra que combinar decide a etapa.
_REGRAS = [
    (APROVADA, ["transformado em norma juridica"]),
    (ENCERRADA, ["arquiv", "retirad", "devolvida", "recusad", "vetado", "perdeu a eficacia",
                 "prejudicialidade", "tramitacao finalizada", "transformado em nova proposicao"]),
    (FORA, ["senado", "sancao", "promulgacao", "autografos", "envio ao executivo",
            "enviada ao congresso", "apreciacao do veto"]),
    (VOTACAO, ["pronta para pauta", "aguardando deliberacao", "redacao final"]),
    (INICIO, ["recebido pelo protocolo", "aguardando despacho do presidente da camara",
              "aguardando distribuicao", "aguardando recebimento", "aguardando leitura",
              "aguardando apoiamento"]),
    (ANALISE, ["parecer", "relator", "comissao", "tramitando em conjunto", "apensacao",
               "vistas", "analise", "aguardando"]),
]


def _normalizar(texto):
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().split())


# Em cerca de 1 de cada 6 proposições recentes a API não informa a situação
# (descricaoSituacao vem nula). Nesses casos usamos a última tramitação,
# que a API sempre informa.
_REGRAS_SEM_SITUACAO = [
    (ANALISE, ["apensa"]),
    (INICIO, ["apresentacao", "distribuicao", "publicacao", "notifica", "recebimento"]),
]


def simplificar_situacao(situacao, ultima_tramitacao=""):
    """Recebe a situação oficial (e a última tramitação, para quando a situação
    vem vazia) e devolve a Etapa correspondente."""
    texto = _normalizar(situacao)
    if not texto:
        tramitacao = _normalizar(ultima_tramitacao)
        for etapa, trechos in _REGRAS_SEM_SITUACAO:
            if tramitacao and any(t in tramitacao for t in trechos):
                return etapa
        return DESCONHECIDA
    for etapa, trechos in _REGRAS:
        if any(t in texto for t in trechos):
            return etapa
    return DESCONHECIDA


def etapa_por_codigo(codigo):
    return next((e for e in ETAPAS if e.codigo == codigo), None)


def pares_da_etapa(codigo, pares):
    """Filtra, de uma lista de pares (situação, última tramitação), os que pertencem à etapa."""
    return [(s, t) for s, t in pares if simplificar_situacao(s, t).codigo == codigo]
