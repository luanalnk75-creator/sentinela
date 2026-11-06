from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError

from proposicoes.coleta import TIPOS_PADRAO, Coletor


class Command(BaseCommand):
    help = "Coleta proposições da API de Dados Abertos da Câmara para o período informado."

    def add_arguments(self, parser):
        parser.add_argument("--inicio", type=date.fromisoformat, help="Data inicial (AAAA-MM-DD). Padrão: 90 dias atrás.")
        parser.add_argument("--fim", type=date.fromisoformat, help="Data final (AAAA-MM-DD). Padrão: hoje.")
        parser.add_argument("--tipos", default=",".join(TIPOS_PADRAO), help="Tipos separados por vírgula. Padrão: PL,PLP,PEC.")
        parser.add_argument("--sem-deputados", action="store_true", help="Não atualiza a lista de deputados.")

    def handle(self, *args, **opcoes):
        fim = opcoes["fim"] or date.today()
        inicio = opcoes["inicio"] or fim - timedelta(days=90)
        if inicio > fim:
            raise CommandError("A data inicial é depois da final.")
        tipos = [t.strip().upper() for t in opcoes["tipos"].split(",") if t.strip()]

        coletor = Coletor()
        self.stdout.write(f"Temas oficiais: {coletor.atualizar_temas()}")
        if not opcoes["sem_deputados"]:
            self.stdout.write(f"Deputados (legislaturas 56 e 57): {coletor.atualizar_deputados()}")

        # Coleta mês a mês para não montar listas enormes de uma vez.
        atual = inicio
        while atual <= fim:
            proximo = min(date(atual.year + (atual.month == 12), atual.month % 12 + 1, 1) - timedelta(days=1), fim)
            self.stdout.write(f"Período {atual:%d/%m/%Y} a {proximo:%d/%m/%Y}")
            r = coletor.coletar(atual, proximo, tipos, progresso=self.stdout.write)
            self.stdout.write(self.style.SUCCESS(
                f"  {r.proposicoes} proposições gravadas, {r.com_tema_oficial} com tema oficial, {r.autorias} autorias"
            ))
            for erro in r.erros[:10]:
                self.stderr.write(f"  erro: {erro}")
            if len(r.erros) > 10:
                self.stderr.write(f"  … e mais {len(r.erros) - 10} erros")
            atual = proximo + timedelta(days=1)
