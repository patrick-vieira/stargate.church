from django.urls import path

from . import views
from .feeds import NoticiasFeed

app_name = "noticias"

urlpatterns = [
    path("autor/<slug:slug>/", views.autor, name="autor"),
    path("noticias/feed/rss/", NoticiasFeed(), name="rss"),
    path("noticias/", views.home, name="home"),
    path("noticias/busca/", views.busca, name="busca"),
    path("tema/<slug:slug>/", views.tema, name="tema"),
    path("artigo/<slug:slug>/", views.artigo, name="artigo"),
    path("artigo/<slug:slug>/comentar/", views.comentar, name="comentar"),
    path(
        "conta/comentarios/<int:pk>/apagar/",
        views.apagar_comentario,
        name="apagar_comentario",
    ),
    path("sobre/", views.pagina, {"nome": "sobre"}, name="sobre"),
    path(
        "como-verificamos/",
        views.pagina,
        {"nome": "como_verificamos"},
        name="como_verificamos",
    ),
    path("privacidade/", views.pagina, {"nome": "privacidade"}, name="privacidade"),
]
