from django.test import SimpleTestCase, TestCase

from proposicoes.coleta import atualizar_tramitacoes, id_da_uri, tratar_proposicoes
from proposicoes.models import Autoria, ClassificacaoTema, Proposicao

from .fakes import ClienteFalso, detalhe, popular_banco


class TratamentoTests(SimpleTestCase):
    def test_limpa_texto_e_datas(self):
        df = tratar_proposicoes([detalhe(1, 10, "  Texto\r\n com   espaços  ")])
        linha = df.iloc[0]
        self.assertEqual(linha["ementa"], "Texto com espaços")
        self.assertEqual(str(linha["data_apresentacao"]), "2025-07-10")
        self.assertEqual(linha["situacao"], "Aguardando Designação de Relator(a)")

    def test_remove_html(self):
        df = tratar_proposicoes([detalhe(1, 10, "Apense-se.<br/>Sujeita ao Plenário.")])
        self.assertEqual(df.iloc[0]["ementa"], "Apense-se. Sujeita ao Plenário.")

    def test_remove_duplicatas_e_registros_sem_ementa(self):
        df = tratar_proposicoes([detalhe(1, 10, "A"), detalhe(1, 10, "A atualizada"), detalhe(2, 20, "")])
        self.assertEqual(df["id"].tolist(), [1])
        self.assertEqual(df.iloc[0]["ementa"], "A atualizada")

    def test_descarta_link_que_nao_e_http(self):
        d = detalhe(1, 10, "A")
        d["urlInteiroTeor"] = "javascript:alert(1)"
        self.assertEqual(tratar_proposicoes([d]).iloc[0]["url_inteiro_teor"], "")

    def test_id_da_uri(self):
        self.assertEqual(id_da_uri("https://x/api/v2/deputados/204541"), 204541)
        self.assertIsNone(id_da_uri(None))


class ColetorTests(TestCase):
    def test_coleta_grava_proposicoes_temas_e_autores(self):
        resultado = popular_banco()
        self.assertEqual(resultado.proposicoes, 3)
        self.assertEqual(resultado.com_tema_oficial, 2)
        self.assertEqual(Proposicao.objects.get(id=1).ementa, "Dispõe sobre a merenda escolar nas escolas públicas.")
        self.assertEqual(list(Proposicao.objects.get(id=2).temas.values_list("nome", flat=True)), ["Saúde"])
        self.assertEqual(Autoria.objects.get(proposicao_id=1).deputado.sigla_uf, "PB")
        self.assertIsNone(Autoria.objects.get(nome="Comissão X").deputado)

    def test_coletar_de_novo_nao_duplica_e_marca_atualizacao(self):
        popular_banco()
        antes = Proposicao.objects.get(id=1).atualizado_em
        popular_banco()
        self.assertGreater(Proposicao.objects.get(id=1).atualizado_em, antes)
        self.assertEqual(Proposicao.objects.count(), 3)
        self.assertEqual(Autoria.objects.count(), 3)
        self.assertEqual(ClassificacaoTema.objects.count(), 2)

    def test_tramitacoes(self):
        popular_banco()
        p = Proposicao.objects.get(id=1)
        self.assertEqual(atualizar_tramitacoes(p, ClienteFalso()), 2)
        self.assertEqual(p.tramitacoes.first().sequencia, 2)
