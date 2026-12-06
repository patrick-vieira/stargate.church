"""Regressão: URLs locais de qualquer CSS devem existir na pasta resolvida."""

import re
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.test import SimpleTestCase


class CssUrlsTests(SimpleTestCase):
    def test_urls_relativos_apontam_para_arquivos_existentes(self):
        root = settings.BASE_DIR / "static"
        for css in sorted(root.rglob("*.css")):
            if css.is_relative_to(root / "lab/vendor"):
                continue
            text = re.sub(r"/\*[\s\S]*?\*/", "", css.read_text(encoding="utf-8"))
            for match in re.finditer(
                r"url\(\s*(['\"]?)(.*?)\1\s*\)", text, re.IGNORECASE
            ):
                url = match[2]
                parts = urlsplit(url)
                if (
                    not parts.path
                    or url.startswith("/")
                    or parts.scheme
                    or parts.netloc
                ):
                    continue
                with self.subTest(css=str(css.relative_to(root)), url=url):
                    target = (css.parent / unquote(parts.path)).resolve()
                    self.assertTrue(target.is_file(), f"Arquivo ausente: {target}")
