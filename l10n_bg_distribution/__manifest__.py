{
    "name": "Bulgaria - Distribution",
    "version": "19.0.1.0.0",
    "category": "Accounting/Localizations",
    "summary": "Bulgarian invoices and cash orders, VAT protocols, cash book, EIK checks and a credit stop "
               "for a wholesale distributor",
    "description": """
Bulgaria - Distribution
=======================

What a Bulgarian wholesale distributor needs on top of the Bulgarian chart of accounts (``l10n_bg``):

* **Invoices in the Bulgarian form** (Art. 114 of the VAT Act): EIK, VAT number and responsible person
  (MOL) of both parties, date of the taxable event, place of the deal, payment method, VAT per rate,
  the legal ground when no VAT is charged, the amount in words in Bulgarian, original and copy.
* **Standard invoice and delivery slip** completed for Bulgaria: date of the taxable event, the EIK and
  VAT number of both parties, labels translated.
* **Cash receipt and cash payment orders** with their own numbering and the amount in words.
* **Protocol under Art. 117 of the VAT Act** for vendor bills with self-assessed VAT (intra-Community
  acquisitions, services from abroad, Art. 163a), numbered when the bill is posted.
* **Cash book and daily cash summary** for any period, per cash desk and bank account.
* **EIK**: label, check digit validation, filled in from the Bulgarian VAT number.
* **Credit stop**: no confirmation and no delivery for customers with overdue invoices or over their
  credit limit, until a user allowed to release the stop does it; the release is logged.
* Quotations are repriced as soon as their pricelist changes; inventory adjustments get a dated reason in
  the user's language; the portal preview opens in the customer's language.

Printed documents follow the language of the partner: a customer with Bulgarian as language gets
Bulgarian documents while the user interface stays in the user's language.
""",
    "author": "KD4 Solutions",
    "license": "LGPL-3",
    "countries": ["bg"],
    "depends": ["l10n_bg", "sale_stock"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence.xml",
        "views/res_partner_views.xml",
        "views/account_move_views.xml",
        "views/account_payment_views.xml",
        "views/sale_order_views.xml",
        "views/report_templates.xml",
        "views/portal_templates.xml",
        "reports/report_invoice_bg.xml",
        "reports/report_cash_order.xml",
        "reports/report_vat_protocol.xml",
        "reports/report_cash_book.xml",
        "reports/report_day_summary.xml",
        "wizard/cash_report_views.xml",
    ],
    "installable": True,
    "application": False,
}
