"""Classificador de temas com aprendizado de máquina.

Ideia: a própria Câmara já marca o tema de boa parte das proposições. Usamos
essas proposições como exemplos para ensinar um modelo a reconhecer o tema
pelo texto da ementa. Depois o modelo sugere temas para as que vieram sem.

Técnicas:
- TF-IDF: transforma cada ementa em números, dando mais peso às palavras
  que são frequentes naquela ementa e raras nas demais;
- Regressão logística "um contra todos": um modelo por tema, que dá a
  probabilidade de a ementa pertencer àquele tema. Uma proposição pode ter
  mais de um tema, então cada tema é decidido separadamente.
"""
from dataclasses import dataclass, field
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MultiLabelBinarizer

from .texto import preparar

LIMIAR = 0.35  # probabilidade mínima para atribuir um tema além do principal


@dataclass
class Metricas:
    exemplos_treino: int
    exemplos_teste: int
    temas: int
    acerto_tema_principal: float  # o tema mais provável está entre os oficiais?
    precisao: float
    revocacao: float
    f1: float
    por_tema: list = field(default_factory=list)  # [(tema, f1, suporte)]


def texto_da_proposicao(ementa, keywords=""):
    return preparar(f"{ementa} {keywords or ''}")


def _novo_pipeline():
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, max_features=40000)),
        ("modelo", OneVsRestClassifier(LogisticRegression(max_iter=2000, C=8.0, class_weight="balanced"))),
    ])


class ClassificadorTemas:
    def __init__(self, pipeline=None, binarizador=None):
        self.pipeline = pipeline
        self.binarizador = binarizador

    # --- Treino e avaliação ---

    @classmethod
    def treinar(cls, textos, rotulos, tamanho_teste=0.2, semente=42):
        """Treina com parte dos dados, mede com o restante e depois treina com tudo.

        textos: lista de strings já preparadas; rotulos: lista de listas de temas.
        Devolve (classificador, metricas).
        """
        binarizador = MultiLabelBinarizer()
        y = binarizador.fit_transform(rotulos)
        x_treino, x_teste, y_treino, y_teste = train_test_split(
            textos, y, test_size=tamanho_teste, random_state=semente
        )
        avaliado = cls(_novo_pipeline().fit(x_treino, y_treino), binarizador)
        metricas = avaliado._avaliar(x_teste, y_teste, len(x_treino))

        final = cls(_novo_pipeline().fit(textos, y), binarizador)
        return final, metricas

    def _avaliar(self, x_teste, y_teste, n_treino):
        probabilidades = self.pipeline.predict_proba(x_teste)
        y_previsto = self._decidir(probabilidades)
        principal = probabilidades.argmax(axis=1)
        acerto = float(np.mean(y_teste[np.arange(len(principal)), principal] == 1))

        f1_por_tema = f1_score(y_teste, y_previsto, average=None, zero_division=0)
        suporte = y_teste.sum(axis=0)
        por_tema = sorted(
            zip(self.binarizador.classes_, f1_por_tema.round(3).tolist(), suporte.tolist(), strict=True),
            key=lambda t: -t[2],
        )
        return Metricas(
            exemplos_treino=n_treino,
            exemplos_teste=len(x_teste),
            temas=len(self.binarizador.classes_),
            acerto_tema_principal=round(acerto, 3),
            precisao=round(float(precision_score(y_teste, y_previsto, average="micro", zero_division=0)), 3),
            revocacao=round(float(recall_score(y_teste, y_previsto, average="micro", zero_division=0)), 3),
            f1=round(float(f1_score(y_teste, y_previsto, average="micro", zero_division=0)), 3),
            por_tema=por_tema,
        )

    @staticmethod
    def _decidir(probabilidades):
        """Marca os temas acima do limiar e sempre inclui o mais provável."""
        decisao = (probabilidades >= LIMIAR).astype(int)
        decisao[np.arange(len(probabilidades)), probabilidades.argmax(axis=1)] = 1
        return decisao

    # --- Uso ---

    def prever(self, textos):
        """Para cada texto, devolve [(tema, probabilidade), ...] do mais provável ao menos."""
        if not textos:
            return []
        probabilidades = self.pipeline.predict_proba(textos)
        decisao = self._decidir(probabilidades)
        temas = self.binarizador.classes_
        resultado = []
        for linha_prob, linha_dec in zip(probabilidades, decisao, strict=True):
            escolhidos = [(temas[i], float(linha_prob[i])) for i in np.flatnonzero(linha_dec)]
            resultado.append(sorted(escolhidos, key=lambda t: -t[1]))
        return resultado

    def palavras_por_tema(self, quantidade=8):
        """As palavras com maior peso para cada tema: ajuda a explicar o modelo."""
        vocabulario = np.array(self.pipeline.named_steps["tfidf"].get_feature_names_out())
        modelos = self.pipeline.named_steps["modelo"].estimators_
        return {
            tema: vocabulario[np.argsort(modelo.coef_[0])[::-1][:quantidade]].tolist()
            for tema, modelo in zip(self.binarizador.classes_, modelos, strict=True)
            if hasattr(modelo, "coef_")
        }

    def salvar(self, caminho):
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"pipeline": self.pipeline, "binarizador": self.binarizador}, caminho)

    @classmethod
    def carregar(cls, caminho):
        dados = joblib.load(caminho)
        return cls(dados["pipeline"], dados["binarizador"])
