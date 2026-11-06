from django.contrib import admin

from .models import Autoria, ClassificacaoTema, Deputado, Proposicao, Tema


class ClassificacaoInline(admin.TabularInline):
    model = ClassificacaoTema
    extra = 0


class AutoriaInline(admin.TabularInline):
    model = Autoria
    extra = 0
    raw_id_fields = ["deputado"]


@admin.register(Proposicao)
class ProposicaoAdmin(admin.ModelAdmin):
    list_display = ["identificacao", "data_apresentacao", "situacao"]
    list_filter = ["sigla_tipo", "situacao"]
    search_fields = ["ementa", "keywords"]
    inlines = [ClassificacaoInline, AutoriaInline]


admin.site.register(Tema)


@admin.register(Deputado)
class DeputadoAdmin(admin.ModelAdmin):
    list_display = ["nome", "sigla_partido", "sigla_uf"]
    list_filter = ["sigla_uf"]
    search_fields = ["nome"]
