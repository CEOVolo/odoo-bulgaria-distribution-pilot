from odoo import models
from odoo.exceptions import UserError

from .sale_order import bg_can_release_credit_stop


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def button_validate(self):
        """A delivery to a customer with overdue debt waits until the credit stop is released."""
        if not bg_can_release_credit_stop(self.env):
            # read as superuser: a warehouse user may have no access to sales orders or invoices
            for picking in self.sudo().filtered(lambda p: p.picking_type_code == "outgoing" and p.sale_id):
                order = picking.sale_id
                if order.bg_credit_release_uid:
                    continue
                reasons = order._bg_credit_stop_reasons(include_order_amount=False)
                if reasons:
                    raise UserError(self.env._(
                        "Delivery %(picking)s is stopped: the customer is on credit stop.\n\n%(reason)s",
                        picking=picking.name, reason="\n".join(reasons),
                    ))
        return super().button_validate()


class StockPickingType(models.Model):
    _inherit = "stock.picking.type"

    def _get_code_report_name(self):
        # Same titles as the stock module, as terms of this module so they can be
        # translated: "Delivery Note" is the Bulgarian "stokova razpiska".
        names = {
            "outgoing": self.env._("Delivery Note"),
            "incoming": self.env._("Goods Receipt Note"),
            "internal": self.env._("Internal Move"),
        }
        return names.get(self.code) or super()._get_code_report_name()
