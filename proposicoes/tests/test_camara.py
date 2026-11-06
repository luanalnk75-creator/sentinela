from unittest import mock

import requests
from django.test import SimpleTestCase

from proposicoes.camara import ClienteCamara, ErroApiCamara


def resposta(status, corpo=None):
    r = mock.Mock(status_code=status, text="")
    r.json.return_value = corpo or {}
    return r


class ClienteCamaraTests(SimpleTestCase):
    def cliente(self, *respostas):
        sessao = mock.Mock(headers={})
        sessao.get.side_effect = list(respostas)
        return ClienteCamara(url_base="https://api", sessao=sessao, espera=0), sessao

    def test_segue_paginacao(self):
        cliente, sessao = self.cliente(
            resposta(200, {"dados": [{"id": 1}], "links": [{"rel": "next"}]}),
            resposta(200, {"dados": [{"id": 2}], "links": []}),
        )
        self.assertEqual(cliente.deputados(57), [{"id": 1}, {"id": 2}])
        self.assertEqual(sessao.get.call_args_list[1].kwargs["params"]["pagina"], 2)

    def test_repete_quando_api_falha(self):
        cliente, sessao = self.cliente(
            resposta(503), requests.ConnectionError("caiu"), resposta(200, {"dados": {"id": 9}}),
        )
        self.assertEqual(cliente.proposicao(9), {"id": 9})
        self.assertEqual(sessao.get.call_count, 3)

    def test_desiste_depois_das_tentativas(self):
        cliente, _ = self.cliente(*[resposta(500)] * 4)
        with self.assertRaises(ErroApiCamara):
            cliente.proposicao(1)

    def test_erro_do_cliente_nao_repete(self):
        cliente, sessao = self.cliente(resposta(400))
        with self.assertRaises(ErroApiCamara):
            cliente.proposicao(1)
        self.assertEqual(sessao.get.call_count, 1)

    def test_404_devolve_vazio(self):
        cliente, _ = self.cliente(resposta(404))
        self.assertEqual(cliente.autores(1), [])
