from odoo import models, tools

from .bg_words import bg_amount_to_words


class ResCurrency(models.Model):
    _inherit = "res.currency"

    def amount_to_text(self, amount):
        """Bulgarian amount in words when the current language is Bulgarian.

        The standard implementation relies on num2words, which has no Bulgarian
        and falls back to English. Every caller (the "amount in words" line of
        the standard invoice, the cash orders, the Bulgarian invoice form) goes
        through this method, so the words follow the language of the document.
        """
        self.ensure_one()
        if tools.get_lang(self.env).code.startswith("bg"):
            return bg_amount_to_words(amount, self.name)
        return super().amount_to_text(amount)
