from django.urls import path

from . import views

app_name = "newsletter"

urlpatterns = [
    path("newsletter/", views.inscrever, name="inscrever"),
    path("newsletter/obrigado/", views.obrigado, name="obrigado"),
    path("newsletter/sair/<uuid:token>/", views.sair, name="sair"),
]
