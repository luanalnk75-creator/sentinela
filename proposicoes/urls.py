from django.urls import path

from . import views

app_name = "proposicoes"

urlpatterns = [
    path("", views.painel, name="painel"),
    path("proposicoes/", views.lista, name="lista"),
    path("proposicoes/<int:id>/", views.detalhe, name="detalhe"),
    path("deputados/", views.deputados, name="deputados"),
    path("sobre/", views.sobre, name="sobre"),
]
