from datetime import date
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from proposicoes.filtros import Filtros
from proposicoes.models import Proposicao

from .fakes import ClienteFalso, popular_banco


class FiltrosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        popular_banco()

    def ids(self, **params):
        return sorted(Filtros.da_requisicao(params).aplicar().values_list("id", flat=True))

    def test_busca_por_numero(self):
        self.assertEqual(self.ids(q="PL 200/2025"), [2])
        self.assertEqual(self.ids(q="300/2025"), [3])

    def test_busca_textual_entende_variacoes(self):
        self.assertEqual(self.ids(q="escola"), [1])  # a ementa diz "escolar"/"escolas"
        self.assertEqual(self.ids(q="saúde mental"), [2])

    def test_filtros_combinados(self):
        self.assertEqual(self.ids(tema="46"), [1])
        self.assertEqual(self.ids(tipo="PEC"), [3])
        self.assertEqual(self.ids(etapa="votacao"), [2])
        self.assertEqual(self.ids(uf="PB"), [1])
        self.assertEqual(self.ids(deputado="20"), [2])
        self.assertEqual(self.ids(inicio="2025-08-01"), [])

    def test_parametros_invalidos_sao_ignorados(self):
        self.assertEqual(self.ids(inicio="ontem", tema="abc"), [1, 2, 3])


class PaginasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        popular_banco()

    def test_painel(self):
        r = self.client.get(reverse("proposicoes:painel"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Temas mais frequentes")
        self.assertEqual(r.context["total"], 3)

    def test_painel_vazio(self):
        r = self.client.get(reverse("proposicoes:painel"), {"inicio": "2030-01-01"})
        self.assertContains(r, "Nenhuma proposição encontrada")

    def test_lista_com_busca(self):
        r = self.client.get(reverse("proposicoes:lista"), {"q": "merenda"})
        self.assertContains(r, "PL 100/2025")
        self.assertNotContains(r, "PL 200/2025")

    @mock.patch("proposicoes.coleta.ClienteCamara", ClienteFalso)
    def test_detalhe_busca_tramitacoes(self):
        r = self.client.get(reverse("proposicoes:detalhe", args=[1]))
        self.assertContains(r, "Em análise")
        self.assertContains(r, "Recebimento")
        self.assertEqual(Proposicao.objects.get(id=1).tramitacoes.count(), 2)

    @mock.patch("proposicoes.coleta.ClienteCamara", side_effect=Exception("sem rede"))
    def test_detalhe_funciona_sem_api(self, _):
        with self.assertLogs("proposicoes.views", "ERROR"):
            r = self.client.get(reverse("proposicoes:detalhe", args=[2]))
        self.assertContains(r, "Não foi possível buscar o histórico")

    def test_detalhe_inexistente(self):
        self.assertEqual(self.client.get(reverse("proposicoes:detalhe", args=[999])).status_code, 404)

    def test_deputados_e_sobre(self):
        self.assertContains(self.client.get(reverse("proposicoes:deputados"), {"uf": "PB"}), "Fulana")
        self.assertEqual(self.client.get(reverse("proposicoes:sobre")).status_code, 200)
