from odoo import fields, models
from odoo.tools.misc import format_date


class StockInventoryAdjustmentName(models.TransientModel):
    """Default reason of an inventory adjustment: translated and dated.

    The reason becomes the reference of the stock moves and of their
    accounting entry. Odoo proposes a fixed English "Physical Inventory"; here
    it follows the user's language and carries the date of the count, so the
    entries of different counts can be told apart in the journal.
    """
    _inherit = "stock.inventory.adjustment.name"

    def _bg_default_inventory_name(self):
        return self.env._("Physical Inventory %(date)s",
                          date=format_date(self.env, fields.Date.context_today(self)))

    inventory_adjustment_name = fields.Char(default=_bg_default_inventory_name)
