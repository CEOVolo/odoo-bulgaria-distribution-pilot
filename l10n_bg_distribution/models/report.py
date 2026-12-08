from odoo import api, models
from odoo.exceptions import UserError


class ReportVatProtocol(models.AbstractModel):
    _name = "report.l10n_bg_distribution.report_vat_protocol"
    _description = "VAT Protocol under Art. 117 of the VAT Act"

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env["account.move"].browse(docids)
        wrong = docs.filtered(lambda move: not move.bg_is_reverse_charge or move.state != "posted")
        if wrong:
            raise UserError(self.env._(
                "A VAT protocol is printed only for posted vendor bills with self-assessed VAT: %s",
                ", ".join(wrong.mapped("display_name")),
            ))
        return {"doc_ids": docs.ids, "doc_model": "account.move", "docs": docs}


class ReportCashOrder(models.AbstractModel):
    _name = "report.l10n_bg_distribution.report_cash_order"
    _description = "Cash Receipt and Payment Order"

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env["account.payment"].browse(docids)
        wrong = docs.filtered(lambda payment: payment.journal_id.type != "cash")
        if wrong:
            raise UserError(self.env._(
                "A cash order is printed only for payments in a cash journal: %s",
                ", ".join(wrong.mapped("display_name")),
            ))
        return {"doc_ids": docs.ids, "doc_model": "account.payment", "docs": docs}
