from django.db.models import Max

from .models import Proposicao


def atualizacao(request):
    """Data da última coleta, mostrada no rodapé de todas as páginas."""
    return {"dados_atualizados_em": Proposicao.objects.aggregate(ultima=Max("atualizado_em"))["ultima"]}
