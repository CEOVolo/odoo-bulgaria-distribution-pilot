# Expected values are Bulgarian number words: test data that has no English source.
from odoo.tests import TransactionCase, tagged

from odoo.addons.l10n_bg_distribution.models.bg_words import bg_amount_to_words, bg_number_to_words


@tagged("post_install", "-at_install")
class TestAmountWords(TransactionCase):

    def test_numbers(self):
        cases = {
            0: "нула",
            1: "един",
            2: "два",
            11: "единадесет",
            21: "двадесет и един",
            100: "сто",
            105: "сто и пет",
            120: "сто и двадесет",
            123: "сто двадесет и три",
            1000: "хиляда",
            1001: "хиляда и един",
            1100: "хиляда и сто",
            1234: "хиляда двеста тридесет и четири",
            2000: "две хиляди",
            2500: "две хиляди и петстотин",
            21000: "двадесет и една хиляди",
            100000: "сто хиляди",
            1000000: "един милион",
            1001005: "един милион хиляда и пет",
            2000000: "два милиона",
            1000000000: "един милиард",
        }
        for number, words in cases.items():
            with self.subTest(number=number):
                self.assertEqual(bg_number_to_words(number), words)

    def test_gender(self):
        self.assertEqual(bg_number_to_words(1, "f"), "една")
        self.assertEqual(bg_number_to_words(1, "n"), "едно")
        self.assertEqual(bg_number_to_words(2, "n"), "две")
        self.assertEqual(bg_number_to_words(22, "f"), "двадесет и две")

    def test_money(self):
        cases = [
            (1234.56, "EUR", "хиляда двеста тридесет и четири евро и петдесет и шест евроцента"),
            (1, "EUR", "едно евро"),
            (2, "EUR", "две евро"),
            (0.01, "EUR", "нула евро и един евроцент"),
            (1001, "EUR", "хиляда и едно евро"),
            (2500, "EUR", "две хиляди и петстотин евро"),
            (-5, "EUR", "минус пет евро"),
            (1.01, "BGN", "един лев и една стотинка"),
            (2.02, "BGN", "два лева и две стотинки"),
            (21.21, "BGN", "двадесет и един лева и двадесет и една стотинки"),
        ]
        for amount, currency, words in cases:
            with self.subTest(amount=amount, currency=currency):
                self.assertEqual(bg_amount_to_words(amount, currency), words)

    def test_currency_amount_to_text(self):
        """The amount in words follows the language of the document."""
        self.env["res.lang"]._activate_lang("bg_BG")
        eur = self.env.ref("base.EUR")
        self.assertEqual(
            eur.with_context(lang="bg_BG").amount_to_text(1234.56),
            "хиляда двеста тридесет и четири евро и петдесет и шест евроцента",
        )
        english = eur.with_context(lang="en_US").amount_to_text(1234.56)
        self.assertIn("thousand", english.lower())
