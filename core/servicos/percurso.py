"""Percurso público de uma série, sem inventar progresso do leitor."""


def episodios_disponiveis(serie, episodios):
    return [
        episodio
        for episodio in episodios
        if episodio.numero > 0
        and episodio.publicado
        and episodio.post_id
        and episodio.post.publicado
        and episodio.post_id != serie.hub_id
    ]


def percurso(serie, episodios, atual=None):
    episodios = episodios_disponiveis(serie, episodios)
    indice = (
        next((i for i, e in enumerate(episodios) if e.pk == atual.pk), None)
        if atual
        else None
    )
    return {
        "episodios": episodios,
        "anterior": episodios[indice - 1]
        if indice is not None and indice > 0
        else None,
        "proximo": episodios[indice + 1]
        if indice is not None and indice + 1 < len(episodios)
        else None,
    }
