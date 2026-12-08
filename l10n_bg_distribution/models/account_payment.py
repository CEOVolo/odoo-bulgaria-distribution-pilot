from odoo import api, fields, models

CASH_ORDER_SEQUENCES = {
    "inbound": "l10n_bg_distribution.cash_receipt_order",
    "outbound": "l10n_bg_distribution.cash_payment_order",
}


class AccountPayment(models.Model):
    """Cash receipt and cash payment orders.

    Odoo numbers the payment itself (PCSH1/2026/00001), but a Bulgarian cash
    desk keeps its own numbering per kind of order, so the order number is a
    separate field, given when a cash payment is confirmed.
    """
    _inherit = "account.payment"

    bg_cash_order_no = fields.Char(string="Cash Order No.", copy=False, readonly=True, index="btree_not_null")
    bg_basis = fields.Char(string="Basis", help="What the money is for; printed on the cash order.")
    bg_annex = fields.Char(string="Attached Documents", help="Documents attached to the cash order.")
    bg_id_document = fields.Char(
        string="Recipient ID Document",
        help="Identity document of the person who receives the money; printed on the cash payment order.",
    )
    bg_amount_words = fields.Char(string="Amount in Words", compute="_compute_bg_amount_words")
    bg_is_cash = fields.Boolean(string="Cash Payment", compute="_compute_bg_is_cash")

    @api.depends("amount", "currency_id")
    @api.depends_context("lang")
    def _compute_bg_amount_words(self):
        for payment in self:
            currency = payment.currency_id or payment.company_id.currency_id
            payment.bg_amount_words = currency.amount_to_text(payment.amount) if currency else False

    @api.depends("journal_id.type")
    def _compute_bg_is_cash(self):
        for payment in self:
            payment.bg_is_cash = payment.journal_id.type == "cash"

    def _bg_assign_cash_order_no(self):
        for payment in self:
            if payment.bg_cash_order_no or payment.journal_id.type != "cash":
                continue
            if payment.state in ("draft", "canceled", "rejected"):
                continue
            code = CASH_ORDER_SEQUENCES.get(payment.payment_type)
            if code:
                payment.bg_cash_order_no = self.env["ir.sequence"].with_company(
                    payment.company_id).next_by_code(code)

    # A payment is confirmed either by action_post() or directly by write() (the
    # "Register Payment" wizard on an invoice), so the number is given in both places.
    @api.model_create_multi
    def create(self, vals_list):
        payments = super().create(vals_list)
        payments._bg_assign_cash_order_no()
        return payments

    def write(self, vals):
        result = super().write(vals)
        if {"state", "journal_id", "payment_type"} & set(vals):
            self._bg_assign_cash_order_no()
        return result

    def bg_paid_documents(self):
        """Numbers of the paid invoices, for the basis of the cash order.

        A vendor bill is known by the supplier's own number (its reference).
        """
        self.ensure_one()
        invoices = self.invoice_ids | self.reconciled_invoice_ids | self.reconciled_bill_ids
        return ", ".join(
            (invoice.is_purchase_document(include_receipts=True) and invoice.ref) or invoice.name
            for invoice in invoices.sorted("id")
        )

    def bg_report_lang(self):
        """Language of the printed cash order: the partner's."""
        self.ensure_one()
        return self.partner_id.lang or self.env.lang
