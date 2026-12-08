from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.l10n_bg_distribution.models.bg_words import bg_amount_to_words

from .common import make_eik


@tagged("post_install", "-at_install")
class TestBgReports(AccountTestInvoicingCommon):
    """Printed documents come out in the language of the partner."""

    @classmethod
    @AccountTestInvoicingCommon.setup_country("bg")
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("bg_BG")
        cls.env["ir.module.module"]._load_module_terms(["l10n_bg_distribution"], ["bg_BG"], overwrite=True)

        cls.bg_company = cls.company_data["company"]
        cls.bg_company.write({"street": "1 Test Street", "city": "Sofia", "vat": "BG" + make_eik("20260201")})
        bulgaria = cls.env.ref("base.bg")
        cls.customer_bg = cls.env["res.partner"].create({
            "name": "Test Customer BG",
            "is_company": True,
            "country_id": bulgaria.id,
            "city": "Plovdiv",
            "vat": "BG" + make_eik("20260202"),
            "lang": "bg_BG",
        })
        cls.customer_en = cls.env["res.partner"].create({
            "name": "Test Customer EN",
            "is_company": True,
            "country_id": bulgaria.id,
            "city": "Varna",
            "vat": "BG" + make_eik("20260203"),
            "lang": "en_US",
        })
        # cash payments go straight to the cash account
        cls.cash_journal = cls.company_data["default_journal_cash"]
        method_lines = cls.cash_journal.inbound_payment_method_line_ids | cls.cash_journal.outbound_payment_method_line_ids
        method_lines.payment_account_id = cls.cash_journal.default_account_id

    def _render(self, report_ref, records):
        html, _report_format = self.env["ir.actions.report"]._render_qweb_html(report_ref, records.ids)
        return html.decode()

    def test_invoice_in_customer_language(self):
        invoice = self._create_invoice_one_line(price_unit=1000.0, partner_id=self.customer_bg, post=True)
        html = self._render("l10n_bg_distribution.report_invoice_bg", invoice)
        self.assertIn(invoice.name, html)
        self.assertIn(self.customer_bg.company_registry, html)
        self.assertIn(bg_amount_to_words(invoice.amount_total, "EUR"), html)
        self.assertNotIn("Date of taxable event", html)

        invoice_en = self._create_invoice_one_line(price_unit=1000.0, partner_id=self.customer_en, post=True)
        html_en = self._render("l10n_bg_distribution.report_invoice_bg", invoice_en)
        self.assertIn("Date of taxable event", html_en)
        self.assertNotIn(bg_amount_to_words(invoice_en.amount_total, "EUR"), html_en)

    def test_zero_rate_ground(self):
        icd_tax = self.env["account.chart.template"].with_company(self.bg_company).ref("l10n_bg_sale_vat_0_icd")
        customer = self.env["res.partner"].create({
            "name": "Test EU Customer",
            "is_company": True,
            "country_id": self.env.ref("base.de").id,
        })
        invoice = self._create_invoice_one_line(
            price_unit=500.0, partner_id=customer, tax_ids=icd_tax, post=True)
        self.assertIn("Art. 53(1)", invoice.bg_vat_ground)
        self.assertIn("Art. 53(1)", self._render("l10n_bg_distribution.report_invoice_bg", invoice))

    def test_cash_order_and_cash_book(self):
        invoice = self._create_invoice_one_line(price_unit=250.0, partner_id=self.customer_bg, post=True)
        payment = self._register_payment(invoice, journal_id=self.cash_journal.id)
        self.assertTrue(payment.bg_cash_order_no)
        self.assertEqual(payment.state, "paid")
        self.assertEqual(invoice.bg_payment_method, "cash")

        html = self._render("l10n_bg_distribution.report_cash_order", payment)
        self.assertIn(payment.bg_cash_order_no, html)
        self.assertIn(bg_amount_to_words(payment.amount, "EUR"), html)

        cash_report = self.env["bg.cash.report"].create({"date_from": payment.date, "date_to": payment.date})
        book = self._render("l10n_bg_distribution.report_cash_book", cash_report)
        self.assertIn(payment.bg_cash_order_no, book)
        summary = self._render("l10n_bg_distribution.report_day_summary", cash_report)
        self.assertIn(self.cash_journal.name, summary)

        bank_payment = self._register_payment(
            self._create_invoice_one_line(price_unit=100.0, partner_id=self.customer_bg, post=True),
            journal_id=self.company_data["default_journal_bank"].id,
        )
        self.assertFalse(bank_payment.bg_cash_order_no)
        with self.assertRaises(UserError):
            self._render("l10n_bg_distribution.report_cash_order", bank_payment)

    def test_vat_protocol(self):
        rc_tax = self.env["account.chart.template"].with_company(self.bg_company).ref(
            "l10n_bg_purchase_vat_20_ftc_ica")
        supplier = self.env["res.partner"].create({
            "name": "Test EU Supplier",
            "is_company": True,
            "country_id": self.env.ref("base.de").id,
        })
        bill = self._create_invoice_one_line(
            move_type="in_invoice", price_unit=1000.0, partner_id=supplier, tax_ids=rc_tax, post=True)
        self.assertTrue(bill.bg_is_reverse_charge)
        self.assertEqual(bill.bg_protocol_ground, "ica")
        self.assertTrue(bill.bg_protocol_no)
        self.assertEqual(bill.bg_tax_summary(), [(20.0, 1000.0, 200.0)])
        self.assertIn(bill.bg_protocol_no, self._render("l10n_bg_distribution.report_vat_protocol", bill))

        ordinary_bill = self._create_invoice_one_line(
            move_type="in_invoice", price_unit=100.0, partner_id=supplier, post=True)
        self.assertFalse(ordinary_bill.bg_is_reverse_charge)
        self.assertFalse(ordinary_bill.bg_protocol_no)
        with self.assertRaises(UserError):
            self._render("l10n_bg_distribution.report_vat_protocol", ordinary_bill)
