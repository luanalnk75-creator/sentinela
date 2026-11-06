"""Uma API da Câmara de mentira, com o mesmo formato de resposta da real,
para os testes não dependerem da internet."""
from datetime import date


def detalhe(id, numero, ementa, situacao="Aguardando Designação de Relator(a)", tipo="PL", data="2025-07-10T10:00", keywords=""):
    return {
        "id": id, "siglaTipo": tipo, "numero": numero, "ano": int(data[:4]),
        "ementa": ementa, "ementaDetalhada": "", "keywords": keywords,
        "dataApresentacao": data, "urlInteiroTeor": f"https://exemplo/{id}.pdf",
        "statusProposicao": {"descricaoSituacao": situacao, "siglaOrgao": "CCJC",
                             "descricaoTramitacao": "Recebimento", "dataHora": data},
    }


class ClienteFalso:
    def __init__(self):
        self.detalhes = {
            1: detalhe(1, 100, "Dispõe sobre a merenda escolar nas escolas públicas.\r\n", keywords="educação, escola"),
            2: detalhe(2, 200, "Institui o programa de saúde mental nas unidades básicas de saúde.", situacao="Pronta para Pauta"),
            3: detalhe(3, 300, "Altera a Constituição para tratar do orçamento.", tipo="PEC", situacao="Arquivada"),
        }
        self.temas_por_id = {1: [46], 2: [56]}  # a 3 vem sem tema oficial
        self.autores_por_id = {
            1: [{"uri": "https://x/api/v2/deputados/10", "nome": "Fulana", "tipo": "Deputado(a)", "ordemAssinatura": 1, "proponente": 1}],
            2: [{"uri": "https://x/api/v2/deputados/20", "nome": "Beltrano", "tipo": "Deputado(a)", "ordemAssinatura": 1, "proponente": 1},
                {"uri": "https://x/api/v2/orgaos/5", "nome": "Comissão X", "tipo": "Órgão", "ordemAssinatura": 2, "proponente": 1}],
            3: [],
        }

    def temas(self):
        return [{"cod": "46", "nome": "Educação"}, {"cod": "56", "nome": "Saúde"}, {"cod": "40", "nome": "Economia"}]

    def deputados(self, legislatura):
        return [
            {"id": 10, "nome": "Fulana", "siglaPartido": "AAA", "siglaUf": "PB", "urlFoto": ""},
            {"id": 20, "nome": "Beltrano", "siglaPartido": "BBB", "siglaUf": "SP", "urlFoto": ""},
        ]

    def proposicoes(self, inicio, fim, tipos, cod_tema=None):
        ids = self.detalhes if cod_tema is None else [i for i, t in self.temas_por_id.items() if cod_tema in t]
        return [{"id": i} for i in ids]

    def proposicao(self, id):
        return self.detalhes[id]

    def autores(self, id):
        return self.autores_por_id[id]

    def tramitacoes(self, id):
        return [
            {"sequencia": 1, "dataHora": "2025-07-10T10:00", "siglaOrgao": "PLEN", "descricaoTramitacao": "Apresentação",
             "descricaoSituacao": None, "despacho": "Apresentação do projeto"},
            {"sequencia": 2, "dataHora": "2025-07-15T09:00", "siglaOrgao": "CCJC", "descricaoTramitacao": "Recebimento",
             "descricaoSituacao": "Aguardando Designação de Relator(a)", "despacho": ""},
        ]


def popular_banco():
    from proposicoes.coleta import Coletor
    coletor = Coletor(cliente=ClienteFalso(), paralelismo=2)
    coletor.atualizar_temas()
    coletor.atualizar_deputados()
    return coletor.coletar(date(2025, 7, 1), date(2025, 7, 31))
