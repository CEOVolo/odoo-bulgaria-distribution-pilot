from odoo import models


class AccountMoveReversal(models.TransientModel):
    _inherit = "account.move.reversal"

    def _prepare_default_reversal(self, move):
        # the reason typed in the wizard is printed on the credit note (Art. 115 of the VAT Act)
        values = super()._prepare_default_reversal(move)
        if self.reason:
            values["bg_credit_reason"] = self.reason
        return values
