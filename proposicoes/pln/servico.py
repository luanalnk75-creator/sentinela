"""Liga o classificador ao banco de dados: treina com as proposições que têm
tema oficial e aplica nas que não têm."""
import json
from dataclasses import asdict

from django.conf import settings
from django.db import transaction

from ..models import ClassificacaoTema, Proposicao, Tema
from .classificador import ClassificadorTemas, texto_da_proposicao

MINIMO_EXEMPLOS = 50


def caminho_metricas():
    return settings.MODELO_PLN_PATH.with_suffix(".json")


def treinar_do_banco():
    """Treina o modelo com os temas oficiais da Câmara e salva modelo e métricas."""
    proposicoes = (
        Proposicao.objects.filter(classificacoes__origem=ClassificacaoTema.ORIGEM_CAMARA)
        .distinct()
        .prefetch_related("classificacoes__tema")
    )
    textos, rotulos = [], []
    for p in proposicoes:
        temas = [c.tema.nome for c in p.classificacoes.all() if c.origem == ClassificacaoTema.ORIGEM_CAMARA]
        textos.append(texto_da_proposicao(p.ementa, p.keywords))
        rotulos.append(temas)
    if len(textos) < MINIMO_EXEMPLOS:
        raise ValueError(f"São necessárias pelo menos {MINIMO_EXEMPLOS} proposições com tema oficial; há {len(textos)}.")

    classificador, metricas = ClassificadorTemas.treinar(textos, rotulos)
    classificador.salvar(settings.MODELO_PLN_PATH)
    dados = asdict(metricas)
    dados["palavras_por_tema"] = classificador.palavras_por_tema()
    caminho_metricas().write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    return classificador, metricas


def carregar_metricas():
    try:
        return json.loads(caminho_metricas().read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def classificar_sem_tema(classificador=None):
    """Sugere temas para as proposições sem tema oficial. Devolve quantas foram classificadas."""
    classificador = classificador or ClassificadorTemas.carregar(settings.MODELO_PLN_PATH)
    sem_tema_oficial = Proposicao.objects.exclude(
        classificacoes__origem=ClassificacaoTema.ORIGEM_CAMARA
    ).only("id", "ementa", "keywords")
    proposicoes = list(sem_tema_oficial)
    previsoes = classificador.prever([texto_da_proposicao(p.ementa, p.keywords) for p in proposicoes])
    temas = {t.nome: t for t in Tema.objects.all()}

    novas = [
        ClassificacaoTema(proposicao=p, tema=temas[nome], origem=ClassificacaoTema.ORIGEM_PLN, confianca=round(prob, 3))
        for p, previsao in zip(proposicoes, previsoes, strict=True)
        for nome, prob in previsao
        if nome in temas
    ]
    with transaction.atomic():
        ClassificacaoTema.objects.filter(origem=ClassificacaoTema.ORIGEM_PLN).delete()
        ClassificacaoTema.objects.bulk_create(novas)
    return len(proposicoes)
