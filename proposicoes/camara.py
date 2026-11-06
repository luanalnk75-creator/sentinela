"""Cliente da API de Dados Abertos da Câmara dos Deputados.

Faz as requisições GET, segue a paginação e repete a chamada quando a API
falha por instabilidade (erros 5xx ou de rede). Não sabe nada do banco de
dados: só busca e devolve os dados como vieram da API.

Documentação da API: https://dadosabertos.camara.leg.br/swagger/api.html
"""
import time

import requests
from django.conf import settings


class ErroApiCamara(Exception):
    pass


class ClienteCamara:
    def __init__(self, url_base=None, sessao=None, tentativas=4, espera=1.0, timeout=30):
        self.url_base = (url_base or settings.CAMARA_API_URL).rstrip("/")
        self.sessao = sessao or requests.Session()
        self.sessao.headers.update({"Accept": "application/json", "User-Agent": "Sentinela/1.0 (TCC)"})
        self.tentativas = tentativas
        self.espera = espera
        self.timeout = timeout

    def _get(self, caminho, params=None):
        url = caminho if caminho.startswith("http") else f"{self.url_base}/{caminho.lstrip('/')}"
        ultimo_erro = None
        for tentativa in range(self.tentativas):
            try:
                resposta = self.sessao.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as erro:
                ultimo_erro = erro
            else:
                if resposta.status_code == 200:
                    return resposta.json()
                if resposta.status_code == 404:
                    return {"dados": None, "links": []}
                if resposta.status_code < 500 and resposta.status_code != 429:
                    raise ErroApiCamara(f"{resposta.status_code} em {url}: {resposta.text[:200]}")
                ultimo_erro = ErroApiCamara(f"{resposta.status_code} em {url}")
            time.sleep(self.espera * (2 ** tentativa))
        raise ErroApiCamara(f"Falha após {self.tentativas} tentativas: {ultimo_erro}")

    def _paginar(self, caminho, params):
        params = {**params, "itens": 100, "pagina": 1}
        resultado = []
        while True:
            corpo = self._get(caminho, params)
            dados = corpo.get("dados") or []
            resultado.extend(dados)
            tem_proxima = any(link.get("rel") == "next" for link in corpo.get("links", []))
            if not tem_proxima or not dados:
                return resultado
            params["pagina"] += 1

    # --- Endpoints usados pelo Sentinela ---

    def temas(self):
        return self._get("referencias/proposicoes/codTema")["dados"]

    def proposicoes(self, inicio, fim, tipos, cod_tema=None):
        """Lista proposições apresentadas entre `inicio` e `fim` (datas)."""
        params = {
            "dataApresentacaoInicio": inicio.isoformat(),
            "dataApresentacaoFim": fim.isoformat(),
            "siglaTipo": ",".join(tipos),
            "ordem": "ASC",
            "ordenarPor": "id",
        }
        if cod_tema:
            params["codTema"] = cod_tema
        return self._paginar("proposicoes", params)

    def proposicao(self, id_proposicao):
        return self._get(f"proposicoes/{id_proposicao}")["dados"]

    def autores(self, id_proposicao):
        return self._get(f"proposicoes/{id_proposicao}/autores")["dados"] or []

    def tramitacoes(self, id_proposicao):
        return self._get(f"proposicoes/{id_proposicao}/tramitacoes")["dados"] or []

    def deputados(self, id_legislatura):
        return self._paginar("deputados", {"idLegislatura": id_legislatura, "ordem": "ASC", "ordenarPor": "nome"})
