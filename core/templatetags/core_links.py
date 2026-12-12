"""Consulta de destinos já resolvidos pelos serviços."""

from django import template

register = template.Library()


@register.filter
def obter(destinos, slug):
    return destinos.get(slug)
