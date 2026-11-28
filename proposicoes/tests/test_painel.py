from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from proposicoes import painel
from proposicoes.filtros import Filtros
from proposicoes.models import Proposicao

from .fakes import popular_banco


class PercentualTests(SimpleTestCase):
    def test_nunca_arredonda_para_100_sem_ser_100(self):
        self.assertEqual(painel.percentual_sem_arredondar_para_cima(7157, 7175), 99.7)
        self.assertEqual(painel.percentual_sem_arredondar_para_cima(9999, 10000), 99.9)
        self.assertEqual(painel.percentual_sem_arredondar_para_cima(5, 5), 100.0)
        self.assertEqual(painel.percentual_sem_arredondar_para_cima(1, 0), 0.0)


class FiltroCruzadoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        popular_banco()

    def test_grafico_de_temas_mostra_todos_os_temas_com_o_escolhido_em_destaque(self):
        g = painel.por_tema(Filtros(tema=56))
        self.assertEqual({i["rotulo"] for i in g["itens"]}, {"Educação", "Saúde"})
        self.assertEqual([i["rotulo"] for i in g["itens"] if i["selecionado"]], ["Saúde"])

    def test_outros_graficos_e_cartoes_respeitam_o_filtro(self):
        filtros = Filtros(tema=56)
        self.assertEqual(painel.resumo(filtros)["total"], 1)
        self.assertEqual(painel.por_etapa(filtros)["base"], 1)

    def test_grafico_de_etapas_ignora_o_proprio_filtro(self):
        g = painel.por_etapa(Filtros(etapa="votacao"))
        self.assertEqual(g["base"], 3)
        self.assertEqual([i["codigo"] for i in g["itens"] if i["selecionado"]], ["votacao"])

    def test_mes_inteiro_fica_selecionado(self):
        filtros = Filtros.da_requisicao({"inicio": "2025-07-01", "fim": "2025-07-31"})
        self.assertEqual(filtros.mes_selecionado, "2025-07")
        g = painel.por_mes(filtros)
        self.assertEqual(g["itens"][0]["fim"], "2025-07-31")
        self.assertTrue(g["itens"][0]["selecionado"])
        self.assertIsNone(Filtros.da_requisicao({"inicio": "2025-07-02", "fim": "2025-07-31"}).mes_selecionado)

    def test_filtro_de_etapa_inclui_proposicoes_sem_situacao(self):
        Proposicao.objects.filter(id=1).update(situacao="", ultima_tramitacao="Distribuição")
        self.assertEqual(list(Filtros(etapa="inicio").aplicar().values_list("id", flat=True)), [1])


class PainelPaginaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        popular_banco()

    def test_mostra_filtros_ativos_com_link_para_remover(self):
        r = self.client.get(reverse("proposicoes:painel"), {"tema": "56", "uf": "SP"})
        self.assertContains(r, "Filtrando por")
        self.assertContains(r, 'href="?uf=SP"')  # remover o tema mantém o estado
        self.assertContains(r, "Limpar filtros")

    def test_percentual_com_uma_casa(self):
        r = self.client.get(reverse("proposicoes:painel"))
        self.assertContains(r, "66,6%")  # 2 de 3 com tema oficial, sem arredondar para cima

    def test_tabela_acessivel_com_os_numeros(self):
        r = self.client.get(reverse("proposicoes:painel"), {"tema": "46"})
        self.assertContains(r, "Ver os números em tabela")
        self.assertContains(r, '<span class="so-leitor">(filtro ativo)</span>')
