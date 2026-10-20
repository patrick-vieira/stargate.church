"""Dados sintéticos: ranking de notícias e limites de paginação."""


def page_bounds(page, size, total):
    if type(page) is not int or type(size) is not int or type(total) is not int:
        raise ValueError("inteiros obrigatórios")
    if page < 1 or not 1 <= size <= 50 or total < 0:
        raise ValueError("fora dos limites")
    start = min((page - 1) * size, total)
    return start, min(start + size, total)


def rank_articles(articles):
    return sorted(
        (a for a in articles if a["published"]), key=lambda a: (-a["score"], a["id"])
    )
