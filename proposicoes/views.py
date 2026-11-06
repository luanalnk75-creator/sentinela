import logging
from urllib.parse import urlencode

import requests
from django.core.paginator import Paginator
from django.db.models import Count, Max, Min, Q
from django.shortcuts import get_object_or_404, render

from . import painel as numeros_painel
from .camara import ClienteCamara, ErroApiCamara
from .coleta import atualizar_tramitacoes
from .filtros import Filtros
from .models import ClassificacaoTema, Deputado, Proposicao, Tema
from .pln.servico import carregar_metricas
from .situacao import ETAPAS

logger = logging.getLogger(__name__)

TIPOS = [("PL", "Projeto de Lei"), ("PLP", "Projeto de Lei Complementar"), ("PEC", "Proposta de Emenda à Constituição")]
UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()


def _contexto_filtros(filtros):
    limites = Proposicao.objects.aggregate(primeira=Min("data_apresentacao"), ultima=Max("data_apresentacao"))
    return {
        "filtros": filtros,
        "temas": Tema.objects.all(),
        "tipos": TIPOS,
        "etapas": ETAPAS[:-1],
        "ufs": UFS,
        "limites": limites,
        "parametros": urlencode(filtros.como_parametros()),
    }


def painel(request):
    filtros = Filtros.da_requisicao(request.GET)
    graficos = {
        "temas": numeros_painel.por_tema(filtros),
        "etapas": numeros_painel.por_etapa(filtros),
        "meses": numeros_painel.por_mes(filtros),
    }
    filtros_ativos = [
        {"campo": campo, "valor": valor, "url_sem": "?" + urlencode(filtros.como_parametros(sem=chaves))}
        for campo, valor, chaves in filtros.rotulos()
    ]
    return render(request, "proposicoes/painel.html", {
        **_contexto_filtros(filtros),
        **numeros_painel.resumo(filtros),
        "graficos": graficos,
        "filtros_ativos": filtros_ativos,
        "parametros_sem_deputado": urlencode(filtros.como_parametros(sem=("deputado",))),
    })


def lista(request):
    filtros = Filtros.da_requisicao(request.GET)
    qs = filtros.aplicar().prefetch_related("classificacoes__tema", "autorias")
    pagina = Paginator(qs, 20).get_page(request.GET.get("pagina"))
    deputado = Deputado.objects.filter(id=filtros.deputado).first() if filtros.deputado else None
    return render(request, "proposicoes/lista.html", {
        **_contexto_filtros(filtros), "pagina": pagina, "deputado": deputado,
    })


def _historico_desatualizado(proposicao):
    """O histórico é buscado na primeira visita e de novo quando a Câmara registra movimentação mais nova."""
    ultima_guardada = proposicao.tramitacoes.aggregate(ultima=Max("data_hora"))["ultima"]
    if ultima_guardada is None:
        return True
    return bool(proposicao.data_ultima_tramitacao and ultima_guardada < proposicao.data_ultima_tramitacao)


def detalhe(request, id):
    proposicao = get_object_or_404(
        Proposicao.objects.prefetch_related("classificacoes__tema", "autorias__deputado"), id=id
    )
    erro_tramitacao = False
    if _historico_desatualizado(proposicao):
        try:
            # Na página, o usuário está esperando: uma tentativa curta, sem insistir.
            atualizar_tramitacoes(proposicao, ClienteCamara(tentativas=1, timeout=8))
        except (ErroApiCamara, requests.RequestException):
            logger.warning("API da Câmara indisponível ao buscar tramitações de %s", id)
            erro_tramitacao = True
    etapa = proposicao.situacao_simples
    return render(request, "proposicoes/detalhe.html", {
        "p": proposicao,
        "etapa": etapa,
        "etapas": ETAPAS[:-1],
        "tramitacoes": proposicao.tramitacoes.all()[:30],
        "tem_historico_guardado": proposicao.tramitacoes.exists(),
        "erro_tramitacao": erro_tramitacao,
        "classificacoes": sorted(proposicao.classificacoes.all(), key=lambda c: (c.origem, -(c.confianca or 1))),
    })


def deputados(request):
    uf = (request.GET.get("uf") or "PB").upper()[:2]
    lista_deputados = (
        Deputado.objects.filter(sigla_uf=uf)
        .annotate(
            total=Count("autorias__proposicao", filter=Q(autorias__proponente=True), distinct=True),
            principal=Count("autorias__proposicao", filter=Q(autorias__ordem=1), distinct=True),
        )
        .filter(total__gt=0)
        .order_by("-total", "nome")
    )
    return render(request, "proposicoes/deputados.html", {"uf": uf, "ufs": UFS, "deputados": lista_deputados})


def sobre(request):
    return render(request, "proposicoes/sobre.html", {
        "metricas": carregar_metricas(),
        "total": Proposicao.objects.count(),
        "etapas": ETAPAS[:-1],
        "pln": ClassificacaoTema.objects.filter(origem=ClassificacaoTema.ORIGEM_PLN).values("proposicao").distinct().count(),
    })
