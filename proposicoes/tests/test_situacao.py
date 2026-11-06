from django.test import SimpleTestCase

from proposicoes.situacao import simplificar_situacao


class SituacaoTests(SimpleTestCase):
    def test_situacoes_comuns(self):
        casos = {
            "Aguardando Designação de Relator(a)": "analise",
            "Aguardando Parecer": "analise",
            "Tramitando em Conjunto": "analise",
            "Pronta para Pauta": "votacao",
            "Arquivada": "encerrada",
            "Retirado pelo(a) Autor(a)": "encerrada",
            "Transformado em Norma Jurídica": "aprovada",
            "Aguardando Apreciação pelo Senado Federal": "fora",
            "Aguardando Sanção": "fora",
            "Aguardando Despacho do Presidente da Câmara dos Deputados": "inicio",
            "Recebido pelo Protocolo Digital": "inicio",
        }
        for situacao, esperado in casos.items():
            with self.subTest(situacao=situacao):
                self.assertEqual(simplificar_situacao(situacao).codigo, esperado)

    def test_vazia_ou_desconhecida(self):
        self.assertEqual(simplificar_situacao("").codigo, "outra")
        self.assertEqual(simplificar_situacao(None).codigo, "outra")
        self.assertEqual(simplificar_situacao("Outros").codigo, "outra")

    def test_ignora_acentos_e_maiusculas(self):
        self.assertEqual(simplificar_situacao("TRANSFORMADO EM NORMA JURIDICA").codigo, "aprovada")

    def test_sem_situacao_usa_a_ultima_tramitacao(self):
        self.assertEqual(simplificar_situacao("", "Distribuição").codigo, "inicio")
        self.assertEqual(simplificar_situacao(None, "Apresentação de Proposição").codigo, "inicio")
        self.assertEqual(simplificar_situacao("", "Despacho de Apensação").codigo, "analise")
        self.assertEqual(simplificar_situacao("", "Algo novo").codigo, "outra")
        # Quando a situação existe, ela vale mais que a tramitação.
        self.assertEqual(simplificar_situacao("Arquivada", "Distribuição").codigo, "encerrada")
