import tempfile
from pathlib import Path

from django.test import SimpleTestCase, TestCase

from proposicoes.models import ClassificacaoTema
from proposicoes.pln.classificador import ClassificadorTemas
from proposicoes.pln.servico import classificar_sem_tema, treinar_do_banco
from proposicoes.pln.texto import preparar, tokenizar

from .fakes import popular_banco

EXEMPLOS = {
    "Educação": ["escola pública ensino fundamental professores", "merenda escolar alunos da rede de ensino",
                 "universidade federal bolsas para estudantes", "creche e educação infantil",
                 "piso salarial dos professores da educação básica"],
    "Saúde": ["hospital atendimento SUS pacientes", "vacinação e saúde da família",
              "medicamentos gratuitos para pacientes do SUS", "saúde mental nos hospitais",
              "atendimento de urgência e emergência em hospitais"],
}


def dados_sinteticos(repeticoes=12):
    textos, rotulos = [], []
    for _ in range(repeticoes):
        for tema, frases in EXEMPLOS.items():
            for f in frases:
                textos.append(preparar(f))
                rotulos.append([tema])
    return textos, rotulos


class TextoTests(SimpleTestCase):
    def test_tokenizar_remove_acentos_e_stopwords(self):
        self.assertEqual(tokenizar("Dispõe sobre a Educação Básica e dá outras providências."), ["educacao", "basica"])


class ClassificadorTests(SimpleTestCase):
    def test_treina_e_preve(self):
        classificador, metricas = ClassificadorTemas.treinar(*dados_sinteticos())
        self.assertGreater(metricas.acerto_tema_principal, 0.9)
        previsao = classificador.prever([preparar("construção de escolas e formação de professores")])
        self.assertEqual(previsao[0][0][0], "Educação")
        self.assertIn("Saúde", classificador.palavras_por_tema())

    def test_salvar_e_carregar(self):
        classificador, _ = ClassificadorTemas.treinar(*dados_sinteticos())
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "modelo.joblib"
            classificador.salvar(caminho)
            carregado = ClassificadorTemas.carregar(caminho)
        texto = preparar("vacina para pacientes do SUS")
        self.assertEqual(carregado.prever([texto]), classificador.prever([texto]))


class ServicoTests(TestCase):
    def test_treinar_exige_minimo_de_exemplos(self):
        popular_banco()
        with self.assertRaises(ValueError):
            treinar_do_banco()

    def test_classifica_so_quem_nao_tem_tema_oficial(self):
        popular_banco()
        classificador, _ = ClassificadorTemas.treinar(*dados_sinteticos())
        n = classificar_sem_tema(classificador)
        self.assertEqual(n, 1)  # só a proposição 3 não tem tema oficial
        sugeridas = ClassificacaoTema.objects.filter(origem=ClassificacaoTema.ORIGEM_PLN)
        self.assertEqual(set(sugeridas.values_list("proposicao_id", flat=True)), {3})
        self.assertTrue(all(0 < c.confianca <= 1 for c in sugeridas))
