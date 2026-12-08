from odoo import models


class AccountTax(models.Model):
    _inherit = "account.tax"

    def bg_is_reverse_charge(self):
        """True for a tax that charges and deducts VAT at the same time (self-assessment).

        The Bulgarian chart defines its intra-Community acquisition taxes
        ("20% EU FTC") and its Art. 82 taxes ("20% FTC 82") as one tax with two
        tax repartition lines of +100 % and -100 %. A group of two taxes that
        cancel each other out (+20 % and -20 %) is the other common shape.
        """
        self.ensure_one()
        if self.amount_type == "group":
            amounts = self.children_tax_ids.mapped("amount")
            return len(amounts) >= 2 and any(amounts) and not round(sum(amounts), 4)
        factors = self.invoice_repartition_line_ids.filtered(
            lambda line: line.repartition_type == "tax").mapped("factor_percent")
        return any(f > 0 for f in factors) and any(f < 0 for f in factors)
