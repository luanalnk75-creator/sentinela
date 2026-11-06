"""Números do painel, no estilo de um painel de BI.

Cada gráfico é calculado com todos os filtros ativos, menos o da sua própria
dimensão. Assim, ao escolher o tema Saúde, os cartões e os outros gráficos
mostram só Saúde, mas o gráfico de temas continua mostrando todos os temas,
com Saúde em destaque. É o "filtro cruzado" de ferramentas como o Power BI.
"""
import calendar
import math

from django.db.models import Count
from django.db.models.functions import TruncMonth

from .models import ClassificacaoTema, Deputado, Proposicao, Tema
from .situacao import ETAPAS, simplificar_situacao

TEMAS_NO_GRAFICO = 12


def percentual_sem_arredondar_para_cima(parte, total):
    """Uma casa decimal, arredondando para baixo: 7.157 de 7.175 vira 99,7, nunca 100,0."""
    if not total:
        return 0.0
    return math.floor(parte * 1000 / total) / 10


def _com_percentual(grafico):
    for item in grafico["itens"]:
        item["pct"] = percentual_sem_arredondar_para_cima(item["total"], grafico["base"])
        item["selecionado"] = item["codigo"] == grafico["selecionado"]
    return grafico


def _base(filtros):
    return Proposicao.objects.filter(id__in=filtros.aplicar().values("id"))


def por_tema(filtros):
    base = _base(filtros.sem("tema"))
    linhas = list(
        Tema.objects.filter(classificacoes__proposicao__in=base)
        .annotate(total=Count("classificacoes__proposicao", distinct=True))
        .order_by("-total", "nome")
        .values("cod", "nome", "total")
    )
    visiveis = linhas[:TEMAS_NO_GRAFICO]
    # O tema escolhido sempre aparece, mesmo fora dos mais frequentes.
    if filtros.tema and all(t["cod"] != filtros.tema for t in visiveis):
        visiveis += [t for t in linhas if t["cod"] == filtros.tema]
    for t in visiveis:
        t["codigo"], t["rotulo"] = t.pop("cod"), t.pop("nome")
    grafico = _com_percentual({"itens": visiveis, "base": base.count(), "selecionado": filtros.tema})
    grafico["altura"] = max(260, 28 * len(visiveis) + 40)
    return grafico


def por_etapa(filtros):
    base = _base(filtros.sem("etapa"))
    contagem = {}
    for linha in base.values("situacao", "ultima_tramitacao").annotate(total=Count("id")):
        etapa = simplificar_situacao(linha["situacao"], linha["ultima_tramitacao"])
        contagem[etapa] = contagem.get(etapa, 0) + linha["total"]
    itens = [{"codigo": e.codigo, "rotulo": e.rotulo, "total": contagem[e]} for e in ETAPAS if contagem.get(e)]
    return _com_percentual({"itens": itens, "base": sum(contagem.values()), "selecionado": filtros.etapa or None})


def por_mes(filtros):
    base = _base(filtros.sem("inicio", "fim"))
    itens = []
    for linha in base.annotate(mes=TruncMonth("data_apresentacao")).values("mes").annotate(total=Count("id")).order_by("mes"):
        mes = linha["mes"]
        ultimo_dia = calendar.monthrange(mes.year, mes.month)[1]
        itens.append({
            "codigo": mes.strftime("%Y-%m"),
            "rotulo": mes.strftime("%m/%Y"),
            "inicio": mes.strftime("%Y-%m-01"),
            "fim": mes.replace(day=ultimo_dia).strftime("%Y-%m-%d"),
            "total": linha["total"],
        })
    return _com_percentual({"itens": itens, "base": base.count(), "selecionado": filtros.mes_selecionado})


def resumo(filtros):
    base = _base(filtros)
    total = base.count()
    com_tema_oficial = base.filter(classificacoes__origem=ClassificacaoTema.ORIGEM_CAMARA).distinct().count()
    ids = base.values("id")
    return {
        "total": total,
        "com_tema_oficial": com_tema_oficial,
        "pct_tema_oficial": percentual_sem_arredondar_para_cima(com_tema_oficial, total),
        "por_tipo": list(base.values("sigla_tipo").annotate(total=Count("id")).order_by("-total")),
        "autores": (
            Deputado.objects.filter(autorias__proposicao__in=ids, autorias__proponente=True)
            .annotate(total=Count("autorias__proposicao", distinct=True))
            .order_by("-total", "nome")[:10]
        ),
        "recentes": base.prefetch_related("classificacoes__tema")[:6],
    }
