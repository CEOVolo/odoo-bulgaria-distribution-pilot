from odoo import api, fields, models


class BgCashReport(models.TransientModel):
    """Cash book per cash desk, and a daily summary of the money in all cash desks and bank accounts."""
    _name = "bg.cash.report"
    _description = "Cash Book and Daily Cash Summary"

    def _default_day(self):
        """The last day with a posted cash or bank entry: "today" may still be empty."""
        line = self.env["account.move.line"].search([
            ("company_id", "=", self.env.company.id),
            ("journal_id.type", "in", ("cash", "bank")),
            ("parent_state", "=", "posted"),
        ], order="date desc", limit=1)
        return line.date or fields.Date.context_today(self)

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    date_from = fields.Date(string="From", required=True, default=_default_day)
    date_to = fields.Date(string="To", required=True, default=_default_day)
    journal_ids = fields.Many2many(
        "account.journal", string="Cash Desks and Banks",
        domain="[('type', 'in', ('cash', 'bank')), ('company_id', '=', company_id)]",
        help="Leave empty for all cash desks and bank accounts.",
    )

    @api.onchange("date_from")
    def _onchange_date_from(self):
        if self.date_from and self.date_to and self.date_to < self.date_from:
            self.date_to = self.date_from

    # ---------------------------------------------------------------- actions

    def action_cash_book(self):
        return self.env.ref("l10n_bg_distribution.action_report_cash_book").report_action(self)

    def action_day_summary(self):
        return self.env.ref("l10n_bg_distribution.action_report_day_summary").report_action(self)

    # ------------------------------------------------------------- report data

    def bg_report_lang(self):
        """The cash book is the company's own document: printed in the company's language."""
        self.ensure_one()
        return self.company_id.partner_id.lang or self.env.lang

    def bg_journals(self):
        self.ensure_one()
        if self.journal_ids:
            return self.journal_ids.sorted("sequence")
        return self.env["account.journal"].search(
            [("type", "in", ("cash", "bank")), ("company_id", "=", self.company_id.id)], order="sequence, id")

    def _bg_money_accounts(self, journal):
        """Accounts holding the money of a journal: its own account and its outstanding accounts.

        Depending on the configuration a payment is posted straight to the cash
        account or to an outstanding receipts/payments account; both are counted.
        """
        accounts = journal.default_account_id
        accounts |= journal._get_journal_inbound_outstanding_payment_accounts()
        accounts |= journal._get_journal_outbound_outstanding_payment_accounts()
        chart = self.env["account.chart.template"].with_company(journal.company_id)
        for ref in ("account_journal_payment_debit_account_id", "account_journal_payment_credit_account_id"):
            accounts |= chart.ref(ref, raise_if_not_found=False) or self.env["account.account"]
        return accounts

    def _bg_domain(self, journal):
        """Posted lines of the money of a journal.

        Every line on the journal's own account counts, whatever its journal: an
        opening balance or a transfer entered as a miscellaneous entry moves the
        money too. Outstanding accounts are shared by several journals, so only
        the lines of this journal are taken from them.
        """
        own = journal.default_account_id
        outstanding = self._bg_money_accounts(journal) - own
        return [
            ("company_id", "=", journal.company_id.id),
            ("parent_state", "=", "posted"),
            "|", ("account_id", "=", own.id),
            "&", ("journal_id", "=", journal.id), ("account_id", "in", outstanding.ids),
        ]

    def _bg_balance_before(self, journal):
        groups = self.env["account.move.line"]._read_group(
            self._bg_domain(journal) + [("date", "<", self.date_from)], aggregates=["balance:sum"])
        return (groups[0][0] or 0.0) if groups else 0.0

    def _bg_period_lines(self, journal):
        return self.env["account.move.line"].search(
            self._bg_domain(journal) + [("date", ">=", self.date_from), ("date", "<=", self.date_to)],
            order="date, move_name, id")

    def bg_book_rows(self, journal):
        """Lines of the cash book with the running balance."""
        rows = []
        balance = self._bg_balance_before(journal)
        for line in self._bg_period_lines(journal):
            payment = line.move_id.origin_payment_id
            balance += line.balance
            rows.append({
                "date": line.date,
                "document": payment.bg_cash_order_no or line.move_id.name,
                "partner": line.partner_id.name or "",
                # the basis of the cash order reads better than the technical label of the line
                "label": payment.bg_basis or payment.memo or line.name or line.move_id.ref or "",
                "debit": line.debit,
                "credit": line.credit,
                "balance": balance,
            })
        return rows

    def bg_opening(self, journal):
        return self._bg_balance_before(journal)

    def bg_closing(self, journal):
        lines = self._bg_period_lines(journal)
        return self._bg_balance_before(journal) + sum(lines.mapped("balance"))

    def bg_summary_rows(self):
        """Per cash desk and bank account: opening balance, receipts, payments, closing balance."""
        rows = []
        for journal in self.bg_journals():
            opening = self._bg_balance_before(journal)
            lines = self._bg_period_lines(journal)
            debit = sum(lines.mapped("debit"))
            credit = sum(lines.mapped("credit"))
            rows.append({
                "journal": journal,
                "opening": opening,
                "debit": debit,
                "credit": credit,
                "closing": opening + debit - credit,
            })
        return rows
