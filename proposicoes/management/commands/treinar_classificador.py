from django.core.management.base import BaseCommand, CommandError

from proposicoes.pln.servico import classificar_sem_tema, treinar_do_banco


class Command(BaseCommand):
    help = "Treina o classificador de temas com os temas oficiais e classifica as proposições sem tema."

    def add_arguments(self, parser):
        parser.add_argument("--sem-aplicar", action="store_true", help="Só treina e mostra as métricas.")

    def handle(self, *args, **opcoes):
        try:
            classificador, m = treinar_do_banco()
        except ValueError as erro:
            raise CommandError(str(erro)) from erro

        self.stdout.write(f"Exemplos: {m.exemplos_treino} para treino, {m.exemplos_teste} para teste, {m.temas} temas")
        self.stdout.write(f"Acerto do tema principal: {m.acerto_tema_principal:.1%}")
        self.stdout.write(f"Precisão: {m.precisao:.1%}  Revocação: {m.revocacao:.1%}  F1: {m.f1:.1%}")
        self.stdout.write("F1 por tema (suporte no teste):")
        for tema, f1, suporte in m.por_tema:
            self.stdout.write(f"  {tema:<50} {f1:.1%}  ({suporte})")

        if not opcoes["sem_aplicar"]:
            n = classificar_sem_tema(classificador)
            self.stdout.write(self.style.SUCCESS(f"{n} proposições sem tema oficial receberam tema sugerido."))
