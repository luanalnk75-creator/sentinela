"""Pré-processamento de texto em português para o PLN.

Passos: deixar em minúsculas, tirar acentos, separar em palavras (tokenização)
e remover palavras que não ajudam a identificar o tema (stopwords).
"""
import re
import unicodedata

# Stopwords comuns do português (sem acento, pois os acentos são removidos antes).
STOPWORDS_PT = set("""
a ao aos aquela aquelas aquele aqueles aquilo as ate com como da das de dela delas dele deles depois do
dos e ela elas ele eles em entre era eram essa essas esse esses esta estas este estes eu foi foram ha
isso isto ja la lhe lhes mais mas me mesmo meu minha muito na nao nas nem no nos nossa nosso num numa
o os ou para pela pelas pelo pelos por qual quando que quem se sem ser seu seus sua suas tambem te tem
ter toda todas todo todos tu um uma umas uns voce sobre sob apos cada outro outra outros outras
quaisquer qualquer forma bem onde assim ainda tal tais
""".split())

# Palavras que aparecem em quase toda ementa e por isso não indicam tema.
STOPWORDS_LEGISLATIVAS = set("""
altera alterar acrescenta acresce dispoe dispor institui instituir estabelece estabelecer cria criar
lei leis decreto decretolei federal art arts artigo artigos inciso incisos paragrafo paragrafos caput
redacao texto da outras providencias providencia nova novo dar dada dado prever preve fim fins sentido
conforme termos relativo relativos relativa relativas pais brasil nacional ambito modo vigor
janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro
""".split())

STOPWORDS = STOPWORDS_PT | STOPWORDS_LEGISLATIVAS

_TOKEN = re.compile(r"[a-z]{3,}")


def remover_acentos(texto):
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def tokenizar(texto):
    """'Dispõe sobre a Educação Básica' → ['educacao', 'basica']"""
    texto = remover_acentos((texto or "").lower())
    return [t for t in _TOKEN.findall(texto) if t not in STOPWORDS]


def preparar(texto):
    """Versão em string, usada pelo vetorizador do scikit-learn."""
    return " ".join(tokenizar(texto))
