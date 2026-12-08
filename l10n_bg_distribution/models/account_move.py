"""Bulgarian invoice requisites and the VAT protocol under Art. 117 of the VAT Act.

Art. 114(1) of the Bulgarian VAT Act lists what an invoice must carry: a
10-digit number, the issue date, the data and VAT numbers of both parties,
the date of the taxable event, the tax base and the VAT per rate, and the
legal ground when no VAT is charged. Common practice adds the responsible
person (MOL) of both parties, the payment method, the place of the deal, the
amount in words and the "prepared by / received by" signatures.
"""
from odoo import api, fields, models
from odoo.tools import LazyTranslate

_lt = LazyTranslate(__name__)

PAYMENT_METHODS = [
    ("bank", "Bank transfer"),
    ("cash", "Cash"),
    ("card", "Card"),
    ("cod", "Cash on delivery"),
]

PROTOCOL_GROUNDS = [
    ("ica", "Art. 84 in connection with Art. 82(2)(3) of the VAT Act: intra-Community acquisition"),
    ("service", "Art. 82(2)(3) of the VAT Act: service from a supplier established abroad"),
    ("import", "Art. 57 of the VAT Act: import"),
    ("art163a", "Art. 163a(2) of the VAT Act: reverse charge"),
]

# zero-rate sale taxes of the Bulgarian chart of accounts -> legal ground printed on the invoice
VAT_GROUNDS = {
    "l10n_bg_sale_vat_0_icd": _lt("Art. 53(1) of the VAT Act: intra-Community supply"),
    "l10n_bg_sale_vat_0_export": _lt("Art. 28 of the VAT Act: export of goods outside the EU"),
    "l10n_bg_sale_vat_0_exempt": _lt("Art. 38(1) of the VAT Act: exempt supply"),
    "l10n_bg_sale_vat_0_21": _lt("Art. 21(2) of the VAT Act: place of supply outside Bulgaria, reverse charge"),
    "l10n_bg_sale_vat_0_140": _lt("Art. 140, 146 and 173 of the VAT Act: zero rate"),
    "l10n_bg_sale_vat_0_tri": _lt("Art. 141 of Directive 2006/112/EC: triangular transaction"),
}
GROUND_REVERSE_CHARGE = _lt("Art. 82(2) of the VAT Act: the tax is charged by the recipient")
GROUND_ZERO_RATE = _lt("Zero rate under the VAT Act")


class AccountMove(models.Model):
    _inherit = "account.move"

    bg_payment_method = fields.Selection(
        PAYMENT_METHODS, string="Payment Method (BG)",
        compute="_compute_bg_payment_method", store=True, readonly=False,
        help="Printed on the Bulgarian invoice. Follows the journal of the actual payment: "
             "a cash journal gives Cash, any other journal Bank transfer.",
    )
    bg_place_of_deal = fields.Char(
        string="Place of the Deal", compute="_compute_bg_place_of_deal", store=True, readonly=False,
        help="Printed on the Bulgarian invoice; the city of the company by default.",
    )
    bg_credit_reason = fields.Char(
        string="Credit Note Reason",
        help="Why the invoiced amount is reduced (Art. 115 of the VAT Act); printed on the credit note.",
    )
    bg_vat_ground = fields.Char(
        string="No-VAT Ground", compute="_compute_bg_vat_ground",
        help="Legal ground printed when no VAT is charged (Art. 114(1)(12) of the VAT Act).",
    )
    bg_is_reverse_charge = fields.Boolean(
        string="Self-assessed VAT", compute="_compute_bg_is_reverse_charge", store=True,
        help="Vendor bill with a tax the company charges and deducts itself: it needs a protocol "
             "under Art. 117 of the VAT Act.",
    )
    bg_protocol_no = fields.Char(
        string="VAT Protocol No.", copy=False, readonly=True, index="btree_not_null",
        help="Number of the protocol under Art. 117 of the VAT Act, given when the bill is posted.",
    )
    bg_protocol_ground = fields.Selection(
        PROTOCOL_GROUNDS, string="Protocol Ground",
        compute="_compute_bg_protocol_ground", store=True, readonly=False,
    )

    # ------------------------------------------------------------------ computes

    @api.depends("matched_payment_ids.journal_id.type", "payment_state")
    def _compute_bg_payment_method(self):
        # a payment decides between cash and bank; otherwise the choice made on the invoice stays
        for move in self:
            journal_types = set(move.matched_payment_ids.journal_id.mapped("type"))
            if journal_types == {"cash"}:
                move.bg_payment_method = "cash"
            elif not move.bg_payment_method or (journal_types and move.bg_payment_method == "cash"):
                move.bg_payment_method = "bank"

    @api.depends("company_id")
    def _compute_bg_place_of_deal(self):
        for move in self:
            move.bg_place_of_deal = move.bg_place_of_deal or move.company_id.city or False

    @api.depends("invoice_line_ids.tax_ids", "move_type")
    def _compute_bg_is_reverse_charge(self):
        for move in self:
            move.bg_is_reverse_charge = move.move_type in ("in_invoice", "in_refund") and any(
                tax.bg_is_reverse_charge() for tax in move.invoice_line_ids.tax_ids)

    @api.depends("bg_is_reverse_charge", "partner_id.country_id", "invoice_line_ids.product_id.type")
    def _compute_bg_protocol_ground(self):
        europe = self.env.ref("base.europe", raise_if_not_found=False)
        for move in self:
            if not move.bg_is_reverse_charge:
                move.bg_protocol_ground = False
                continue
            country = move.partner_id.commercial_partner_id.country_id
            products = move.invoice_line_ids.product_id
            if country.code == "BG":
                move.bg_protocol_ground = "art163a"
            elif products and all(product.type == "service" for product in products):
                move.bg_protocol_ground = "service"
            elif europe and country in europe.country_ids:
                move.bg_protocol_ground = "ica"
            else:
                move.bg_protocol_ground = "import"

    @api.depends("invoice_line_ids.tax_ids", "bg_is_reverse_charge")
    @api.depends_context("lang")
    def _compute_bg_vat_ground(self):
        for move in self:
            move.bg_vat_ground = move._bg_vat_ground() or False

    def _bg_vat_ground(self):
        self.ensure_one()
        if self.bg_is_reverse_charge:
            return self.env._(GROUND_REVERSE_CHARGE)
        taxes = self.invoice_line_ids.tax_ids
        if not taxes or any(taxes.mapped("amount")) or not self.is_sale_document(include_receipts=True):
            return ""
        keys = self._bg_chart_tax_keys(taxes)
        for key, ground in VAT_GROUNDS.items():
            if key in keys:
                return self.env._(ground)
        return self.env._(GROUND_ZERO_RATE)

    @api.model
    def _bg_chart_tax_keys(self, taxes):
        """Chart template ids of taxes ("l10n_bg_sale_vat_0_icd"), from their external ids."""
        keys = set()
        for tax_id, xmlids in taxes._get_external_ids().items():
            prefix = "account.%s_" % self.env["account.tax"].browse(tax_id).company_id.id
            keys.update(xmlid[len(prefix):] for xmlid in xmlids if xmlid.startswith(prefix))
        return keys

    @api.depends_context("lang")
    def _compute_amount_total_words(self):
        # the words follow the language of the document (see res.currency.amount_to_text)
        return super()._compute_amount_total_words()

    # --------------------------------------------------- date of the taxable event

    @api.depends("country_code", "move_type")
    def _compute_show_taxable_supply_date(self):
        super()._compute_show_taxable_supply_date()
        for move in self.filtered(lambda m: m.country_code == "BG" and m.is_invoice(include_receipts=True)):
            move.show_taxable_supply_date = True

    @api.depends("country_code")
    def _compute_taxable_supply_date_placeholder(self):
        super()._compute_taxable_supply_date_placeholder()
        for move in self.filtered(lambda m: m.country_code == "BG"):
            move.taxable_supply_date_placeholder = self.env._("Delivery or invoice date")

    def bg_taxable_event_date(self):
        """Date of the taxable event: set by hand, else the delivery date, else the invoice date.

        A credit note has its own taxable event: the date it is issued.
        """
        self.ensure_one()
        if self.move_type in ("out_refund", "in_refund"):
            return self.taxable_supply_date or self.invoice_date or self.date
        return self.taxable_supply_date or self.delivery_date or self.invoice_date or self.date

    # ------------------------------------------------------------ VAT protocol

    def _post(self, soft=True):
        posted = super()._post(soft=soft)
        for move in posted.filtered(lambda m: m.bg_is_reverse_charge and not m.bg_protocol_no):
            move.bg_protocol_no = self.env["ir.sequence"].with_company(move.company_id).next_by_code(
                "l10n_bg_distribution.vat_protocol")
        return posted

    def bg_tax_summary(self):
        """[(rate, base, VAT)] of the self-assessed VAT in company currency, for the protocol.

        Read from the posted tax lines: of the +100 % / -100 % pair only the
        charged half is taken.
        """
        self.ensure_one()
        rows = {}
        for line in self.line_ids.filtered("tax_line_id"):
            tax = line.tax_line_id
            if not (line.group_tax_id or tax).bg_is_reverse_charge():
                continue
            if line.tax_repartition_line_id.factor_percent < 0 or tax.amount < 0:
                continue
            row = rows.setdefault(tax.amount, [0.0, 0.0])
            row[0] += abs(line.tax_base_amount)
            row[1] += abs(line.balance)
        return [(rate, base, vat) for rate, (base, vat) in sorted(rows.items(), reverse=True)]

    # ------------------------------------------------------- printing helpers

    def bg_report_lang(self):
        """Language of the printed documents: the customer's or the supplier's."""
        self.ensure_one()
        return self.partner_id.lang or self.env.lang

    def bg_lines(self):
        """Lines to print: in Odoo 19 product lines have display_type "product"."""
        self.ensure_one()
        return self.invoice_line_ids.filtered(lambda line: line.display_type == "product")

    def bg_line_label(self, line):
        """Line label without the "[CODE] " prefix and without repeated lines."""
        name = (line.name or "").strip()
        code = line.product_id.default_code
        if code and name.startswith("[%s]" % code):
            name = name[len(code) + 2:].strip()
        parts, seen = [], set()
        for chunk in name.splitlines():
            chunk = chunk.strip()
            if chunk and chunk not in seen:
                seen.add(chunk)
                parts.append(chunk)
        return ", ".join(parts) if parts else name

    def bg_vat_rows(self):
        """[(label, VAT amount)] per VAT group, from the tax totals of the invoice."""
        self.ensure_one()
        if self.bg_is_reverse_charge or not self.tax_totals:
            return []
        rows = []
        for subtotal in self.tax_totals.get("subtotals", []):
            for group in subtotal.get("tax_groups", []):
                tax_group = self.env["account.tax.group"].browse(group["id"])
                rows.append((tax_group.name, group["tax_amount_currency"]))
        return rows

    def bg_is_cash_basis(self):
        """Supply under the cash accounting regime (Chapter 17a of the VAT Act)."""
        self.ensure_one()
        return any(tax.tax_exigibility == "on_payment" for tax in self.bg_lines().tax_ids)

    def bg_author(self):
        """"Prepared by": the salesperson, or the responsible person of the company."""
        self.ensure_one()
        user = self.invoice_user_id
        if user and not user._is_superuser():
            return user.name
        return self.company_id.bg_mol or ""

    def bg_parties(self):
        """Supplier and recipient of the document: swapped on vendor bills."""
        self.ensure_one()
        own = self.company_id.partner_id.commercial_partner_id
        other = self.partner_id.commercial_partner_id
        if self.move_type in ("in_invoice", "in_refund", "in_receipt"):
            return other, own
        return own, other
