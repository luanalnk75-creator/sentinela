"""Filtros usados pelo painel e pela lista de proposições.

Os dois leem os mesmos parâmetros da URL (?inicio=…&tema=…), então o usuário
pode sair do painel para a lista sem perder o recorte escolhido.
"""
import calendar
import re
from dataclasses import dataclass, replace
from datetime import date

from django.contrib.postgres.search import SearchQuery, SearchVector
from django.db.models import Q

from .models import Deputado, Proposicao, Tema
from .situacao import etapa_por_codigo, pares_da_etapa

_NUMERO = re.compile(r"^\s*(?P<tipo>[a-zA-Z]{2,4})?\s*(?P<numero>\d+)\s*/\s*(?P<ano>\d{4})\s*$")


def _data(valor):
    try:
        return date.fromisoformat(valor) if valor else None
    except ValueError:
        return None


def _inteiro(valor):
    try:
        return int(valor) if valor else None
    except ValueError:
        return None


@dataclass
class Filtros:
    q: str = ""
    inicio: date | None = None
    fim: date | None = None
    tema: int | None = None
    tipo: str = ""
    etapa: str = ""
    uf: str = ""
    deputado: int | None = None

    @classmethod
    def da_requisicao(cls, params):
        return cls(
            q=(params.get("q") or "").strip()[:200],
            inicio=_data(params.get("inicio")),
            fim=_data(params.get("fim")),
            tema=_inteiro(params.get("tema")),
            tipo=(params.get("tipo") or "").strip().upper()[:10],
            etapa=(params.get("etapa") or "").strip()[:20],
            uf=(params.get("uf") or "").strip().upper()[:2],
            deputado=_inteiro(params.get("deputado")),
        )

    @property
    def tema_obj(self):
        return Tema.objects.filter(cod=self.tema).first() if self.tema else None

    def aplicar(self, qs=None):
        qs = Proposicao.objects.all() if qs is None else qs
        if self.inicio:
            qs = qs.filter(data_apresentacao__gte=self.inicio)
        if self.fim:
            qs = qs.filter(data_apresentacao__lte=self.fim)
        if self.tema:
            qs = qs.filter(classificacoes__tema_id=self.tema)
        if self.tipo:
            qs = qs.filter(sigla_tipo=self.tipo)
        if self.etapa:
            pares = Proposicao.objects.values_list("situacao", "ultima_tramitacao").distinct()
            escolhidos = pares_da_etapa(self.etapa, pares)
            com_situacao = {s for s, _ in escolhidos if s}
            sem_situacao = {t for s, t in escolhidos if not s}
            qs = qs.filter(Q(situacao__in=com_situacao) | Q(situacao="", ultima_tramitacao__in=sem_situacao))
        if self.uf:
            qs = qs.filter(autorias__deputado__sigla_uf=self.uf)
        if self.deputado:
            qs = qs.filter(autorias__deputado_id=self.deputado)
        if self.q:
            qs = self._buscar(qs)
        return qs.distinct()

    def _buscar(self, qs):
        numero = _NUMERO.match(self.q)
        if numero:
            qs = qs.filter(numero=int(numero["numero"]), ano=int(numero["ano"]))
            return qs.filter(sigla_tipo=numero["tipo"].upper()) if numero["tipo"] else qs
        # Busca textual do PostgreSQL em português (entende plurais e variações)
        # combinada com uma busca simples por trecho.
        vetor = SearchVector("ementa", "keywords", config="portuguese")
        consulta = SearchQuery(self.q, config="portuguese", search_type="websearch")
        return qs.annotate(busca=vetor).filter(Q(busca=consulta) | Q(ementa__icontains=self.q))

    def como_parametros(self, sem=()):
        """Parâmetros da URL para manter o filtro em links."""
        valores = {
            "q": self.q, "inicio": self.inicio.isoformat() if self.inicio else "",
            "fim": self.fim.isoformat() if self.fim else "", "tema": self.tema or "",
            "tipo": self.tipo, "etapa": self.etapa, "uf": self.uf, "deputado": self.deputado or "",
        }
        return {k: v for k, v in valores.items() if v and k not in sem}

    @property
    def ativo(self):
        return bool(self.como_parametros())

    def sem(self, *campos):
        """Cópia do filtro sem alguns campos. Cada gráfico do painel usa todos os
        filtros menos o da sua própria dimensão, para continuar mostrando as
        outras opções com a escolhida em destaque."""
        return replace(self, **{c: (None if c in ("inicio", "fim", "tema", "deputado") else "") for c in campos})

    @property
    def mes_selecionado(self):
        """'AAAA-MM' quando o período é exatamente um mês inteiro."""
        if self.inicio and self.fim and self.inicio.day == 1 and (self.inicio.year, self.inicio.month) == (self.fim.year, self.fim.month):
            if self.fim.day == calendar.monthrange(self.fim.year, self.fim.month)[1]:
                return self.inicio.strftime("%Y-%m")
        return None

    def rotulos(self):
        """Filtros ativos em texto, com os parâmetros que cada um ocupa na URL."""
        itens = []
        if self.q:
            itens.append(("Busca", f"“{self.q}”", ("q",)))
        if self.inicio or self.fim:
            if self.mes_selecionado:
                texto = self.inicio.strftime("%m/%Y")
            else:
                de = self.inicio.strftime("%d/%m/%Y") if self.inicio else "o início"
                ate = self.fim.strftime("%d/%m/%Y") if self.fim else "hoje"
                texto = f"{de} a {ate}"
            itens.append(("Período", texto, ("inicio", "fim")))
        if self.tema:
            tema = self.tema_obj
            itens.append(("Tema", tema.nome if tema else str(self.tema), ("tema",)))
        if self.tipo:
            itens.append(("Tipo", self.tipo, ("tipo",)))
        if self.etapa:
            etapa = etapa_por_codigo(self.etapa)
            itens.append(("Andamento", etapa.rotulo if etapa else self.etapa, ("etapa",)))
        if self.uf:
            itens.append(("Estado do autor", self.uf, ("uf",)))
        if self.deputado:
            deputado = Deputado.objects.filter(id=self.deputado).first()
            itens.append(("Deputado", deputado.nome if deputado else str(self.deputado), ("deputado",)))
        return itens
