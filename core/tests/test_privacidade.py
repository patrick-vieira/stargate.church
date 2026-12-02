import hashlib

from django.test import SimpleTestCase, override_settings

from core.servicos.privacidade import chave_ip
from leitores import limite


class ChaveIpTests(SimpleTestCase):
    def test_mesmo_ip_mesma_chave(self):
        self.assertEqual(chave_ip("1.2.3.4", "x"), chave_ip("1.2.3.4", "x"))

    def test_ips_diferentes_chaves_diferentes(self):
        self.assertNotEqual(chave_ip("1.2.3.4", "x"), chave_ip("1.2.3.5", "x"))

    def test_contextos_diferentes_chaves_diferentes(self):
        self.assertNotEqual(chave_ip("1.2.3.4", "a"), chave_ip("1.2.3.4", "b"))

    def test_nao_e_o_sha256_simples(self):
        ip = "1.2.3.4"
        chave = chave_ip(ip, "x")
        self.assertNotEqual(chave, hashlib.sha256(ip.encode()).hexdigest())
        self.assertNotEqual(chave, hashlib.sha256(b"x:" + ip.encode()).hexdigest())
        self.assertNotIn(ip, chave)

    def test_outro_secret_key_muda_a_chave(self):
        with override_settings(SECRET_KEY="chave-de-teste-a" * 4):
            a = chave_ip("1.2.3.4", "x")
        with override_settings(SECRET_KEY="chave-de-teste-b" * 4):
            b = chave_ip("1.2.3.4", "x")
        self.assertNotEqual(a, b)

    def test_chave_do_cache_mantem_o_formato(self):
        r = limite.Regra("entrada_ip", 5, 60)
        chave = limite._chave(r, "1.2.3.4")
        prefixo = "leitores:limite:entrada_ip:"
        self.assertTrue(chave.startswith(prefixo))
        resumo = chave[len(prefixo) :]
        self.assertEqual(len(resumo), 40)
        self.assertEqual(resumo, chave_ip("1.2.3.4", "entrada_ip")[:40])
        self.assertNotEqual(resumo, hashlib.sha256(b"1.2.3.4").hexdigest()[:40])
