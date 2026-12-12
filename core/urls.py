from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("midia-membros/<str:nome>/", views.midia_membros, name="midia_membros"),
    path("museu/", views.museu, name="museu"),
    path(
        "museu/<slug:serie>/video/<int:bloco>/", views.museu_video, name="museu_video"
    ),
    path(
        "museu/<slug:serie>/audio/<int:bloco>/<str:tipo>/",
        views.museu_audio,
        name="museu_audio",
    ),
    path("", views.home, name="home"),
    path("robots.txt", views.robots, name="robots"),
    path("favicon.ico", views.favicon, name="favicon"),
    path("lab/spike/", views.lab_spike, name="lab_spike"),
    path("imersivo/<slug:slug>/", views.imersivo, name="imersivo"),
    path("series/", views.series, name="series"),
    path("series/<slug:serie>/", views.serie, name="serie"),
    path("series/<slug:serie>/<slug:episodio>/", views.episodio, name="episodio"),
    path("placar/voto/", views.placar_voto, name="placar_voto"),
    path("saude/", views.saude, name="saude"),
    path("versao/", views.versao, name="versao"),
]
