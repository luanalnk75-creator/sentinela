"""Modelos do Sentinela.

Cada tabela guarda uma parte dos dados que vêm da API de Dados Abertos da
Câmara. Os ids das proposições, temas e deputados são os mesmos da Câmara,
o que permite atualizar os dados sem criar duplicatas.
"""
from django.db import models
from django.urls import reverse

from .situacao import simplificar_situacao


class Tema(models.Model):
    """Tema oficial da Câmara (ex.: Saúde, Educação)."""

    cod = models.IntegerField(primary_key=True)
    nome = models.CharField(max_length=120)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Deputado(models.Model):
    id = models.IntegerField(primary_key=True)
    nome = models.CharField(max_length=200)
    sigla_partido = models.CharField(max_length=30, blank=True)
    sigla_uf = models.CharField(max_length=2, blank=True)
    url_foto = models.URLField(blank=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self):
        if self.sigla_partido:
            return f"{self.nome} ({self.sigla_partido}-{self.sigla_uf})"
        return self.nome


class Proposicao(models.Model):
    id = models.IntegerField(primary_key=True)
    sigla_tipo = models.CharField(max_length=20)
    numero = models.IntegerField()
    ano = models.IntegerField()
    ementa = models.TextField()
    ementa_detalhada = models.TextField(blank=True)
    keywords = models.TextField(blank=True)
    data_apresentacao = models.DateField(db_index=True)
    situacao = models.CharField(max_length=200, blank=True, db_index=True)
    orgao_atual = models.CharField(max_length=50, blank=True)
    ultima_tramitacao = models.CharField(max_length=300, blank=True)
    data_ultima_tramitacao = models.DateTimeField(null=True, blank=True)
    url_inteiro_teor = models.URLField(max_length=500, blank=True)
    temas = models.ManyToManyField(Tema, through="ClassificacaoTema", related_name="proposicoes")
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-data_apresentacao", "-id"]
        verbose_name = "proposição"
        verbose_name_plural = "proposições"

    def __str__(self):
        return self.identificacao

    @property
    def identificacao(self):
        return f"{self.sigla_tipo} {self.numero}/{self.ano}"

    @property
    def situacao_simples(self):
        return simplificar_situacao(self.situacao, self.ultima_tramitacao)

    @property
    def url_camara(self):
        return f"https://www.camara.leg.br/propostas-legislativas/{self.id}"

    def get_absolute_url(self):
        return reverse("proposicoes:detalhe", args=[self.id])


class ClassificacaoTema(models.Model):
    """Liga uma proposição a um tema e diz de onde veio essa informação."""

    ORIGEM_CAMARA = "camara"
    ORIGEM_PLN = "pln"
    ORIGENS = [(ORIGEM_CAMARA, "Câmara"), (ORIGEM_PLN, "Classificação automática (PLN)")]

    proposicao = models.ForeignKey(Proposicao, on_delete=models.CASCADE, related_name="classificacoes")
    tema = models.ForeignKey(Tema, on_delete=models.CASCADE, related_name="classificacoes")
    origem = models.CharField(max_length=10, choices=ORIGENS)
    confianca = models.FloatField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["proposicao", "tema"], name="tema_unico_por_proposicao"),
        ]


class Autoria(models.Model):
    proposicao = models.ForeignKey(Proposicao, on_delete=models.CASCADE, related_name="autorias")
    nome = models.CharField(max_length=300)
    tipo = models.CharField(max_length=100, blank=True)
    deputado = models.ForeignKey(Deputado, null=True, blank=True, on_delete=models.SET_NULL, related_name="autorias")
    ordem = models.IntegerField(default=1)
    proponente = models.BooleanField(default=True)

    class Meta:
        ordering = ["ordem"]

    def __str__(self):
        return self.nome


class Tramitacao(models.Model):
    proposicao = models.ForeignKey(Proposicao, on_delete=models.CASCADE, related_name="tramitacoes")
    sequencia = models.IntegerField()
    data_hora = models.DateTimeField(null=True)
    sigla_orgao = models.CharField(max_length=50, blank=True)
    descricao = models.CharField(max_length=300, blank=True)
    situacao = models.CharField(max_length=200, blank=True)
    despacho = models.TextField(blank=True)

    class Meta:
        ordering = ["-sequencia"]
        constraints = [
            models.UniqueConstraint(fields=["proposicao", "sequencia"], name="sequencia_unica_por_proposicao"),
        ]
