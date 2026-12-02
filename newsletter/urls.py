from django.urls import path

from . import views

app_name = "newsletter"

urlpatterns = [
    path("newsletter/", views.inscrever, name="inscrever"),
    path("newsletter/obrigado/", views.obrigado, name="obrigado"),
    path("newsletter/sair/<uuid:token>/", views.sair, name="sair"),
    path(
        "newsletter/sair/<uuid:token>/guardar/",
        views.guardar_na_conta,
        name="guardar_na_conta",
    ),
    path("newsletter/saiu/", views.saiu, name="saiu"),
]
