"""Demo data for a fictional building-materials distributor, Vitosha Building Supplies EOOD.

Run it once on a fresh database (``odoo db init <name> --country BG``, then
install ``bg_distribution_demo``), from ``odoo shell``::

    env["bg.distribution.demo.seed"].run()
    env.cr.commit()

The builder goes step by step: languages, company and bank account, people,
settings, journals and opening balances, Bulgarian labels of the taxes and the
payment terms, customers and suppliers, catalog, pricelists, goods received
from suppliers (one of them an EU supplier whose bill needs a VAT protocol),
sales orders, deliveries, invoices in one 10-digit series with a credit note,
bank and cash payments with their cash orders, a physical inventory, and the
credit stop cases.

Customers with the Bulgarian language get their documents in Bulgarian: the
product names and the few texts of this file that end up on printed documents
are English terms with their Bulgarian wording in ``i18n/bg.po``. Dates are
relative to the day of the run and nothing is random, so every rebuild gives
the same documents.
"""
import base64
import logging
import secrets
import time
from datetime import datetime, timedelta

from stdnum.iso7064 import mod_11_10
from stdnum.ro import cui as ro_cui

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import LazyTranslate, file_open, html2plaintext

from odoo.addons.l10n_bg_distribution.models.bg_eik import eik_check_digit

_lt = LazyTranslate(__name__)
_logger = logging.getLogger(__name__)

TZ = "Europe/Sofia"
EMAIL_DOMAIN = "vitosha-building.example"

CONTEXT = {
    "mail_create_nolog": True,
    "mail_create_nosubscribe": True,
    "mail_notrack": True,
    "mail_auto_subscribe_no_notify": True,
    "mail_activity_quick_update": True,
    "tracking_disable": True,
    "no_reset_password": True,
    "tz": TZ,
    "lang": "en_GB",
}

COMPANY = {
    "name": "Vitosha Building Supplies EOOD",
    "street": "Warehouse 4, Vitosha Logistics Park",
    "city": "Sofia",
}
COMPANY_EIK = "99990001"  # first eight digits; the check digit is computed
COMPANY_MOL = "Ivaylo Stanchev"
BANK = ("Vitex Trade Bank AD", "XVTBBGSF")
BANK_BBAN = "XVTB96611000123456"  # bank code, branch, account type, account

CASH_DESK = _lt("Main Cash Desk")
CURRENT_ACCOUNT = _lt("Current Account")
RETURN_REASON = _lt("10 damaged plasterboard sheets returned")
# the note of a payment term, as Odoo writes it: "Payment terms: 30 Days"
PAYMENT_TERMS_NOTE = _lt("Payment terms: %s")

STAFF = [
    # key, name, login, job title, groups (base.group_user is added)
    ("sales_manager", "Plamen Rusev", "plamen.rusev", "Head of Sales", [
        "sales_team.group_sale_manager", "stock.group_stock_user", "account.group_account_invoice",
    ]),
    ("salesperson", "Desislava Koleva", "desislava.koleva", "Sales Representative", [
        "sales_team.group_sale_salesman", "stock.group_stock_user",
    ]),
    # the accounting administrator may release the credit stop
    ("accountant", "Nadezhda Ilieva", "nadezhda.ilieva", "Chief Accountant", [
        "account.group_account_manager", "sales_team.group_sale_salesman_all_leads",
    ]),
    ("warehouse", "Stoyan Vasilev", "stoyan.vasilev", "Warehouse Manager", [
        "stock.group_stock_manager",
    ]),
]
DEMO_USER = ("Teodora Nikolova", "Operations Manager")
# sales, invoicing, inventory, the cash book; not the release of the credit stop, not settings
DEMO_GROUPS = [
    "sales_team.group_sale_manager", "stock.group_stock_manager", "account.group_account_invoice",
]

CUSTOMERS = [
    # key, name, city, country, number (EIK without check digit / VAT base), language,
    # payment term, MOL, credit limit
    ("kranbuild", "Kranbuild Contractors OOD", "Sofia", "BG", "99990002", "bg_BG", "30", "Rumen Kostov", 0),
    ("belmarin", "Belmarin Construction AD", "Varna", "BG", "99990003", "bg_BG", "30", "Galina Petkova", 10000),
    ("tundzha", "Tundzha Renovations EOOD", "Yambol", "BG", "99990004", "bg_BG", "15", "Hristo Yanev", 0),
    ("stenata", "Stenata Interiors OOD", "Burgas", "BG", "99990005", "bg_BG", "30", "Milena Todorova", 0),
    ("iskra", "Iskra Home Builders EOOD", "Ruse", "BG", "99990006", "bg_BG", "immediate", "Boris Angelov", 0),
    ("danubia", "Danubia Construct SRL", "Giurgiu", "RO", "9999000", "en_GB", "30", False, 0),
]
PRIVATE_CUSTOMER = ("private", "Dimitar Hristov", "Pernik")

SUPPLIERS = [
    # key, name, city, country, number, language, MOL
    ("velcem", "Velcem Industries AD", "Shumen", "BG", "99990011", "bg_BG", "Petar Dragnev"),
    ("mixtera", "Mixtera Building Chemicals OOD", "Plovdiv", "BG", "99990012", "bg_BG", "Svetla Marinova"),
    ("gipsaro", "Gipsaro Boards EOOD", "Stara Zagora", "BG", "99990013", "bg_BG", "Lyubomir Kirov"),
    ("profilen", "Profilen Metal OOD", "Gabrovo", "BG", "99990014", "bg_BG", "Ventsislav Doychev"),
    ("isolva", "Isolva Insulation GmbH", "Regensburg", "DE", "99900001", "en_GB", False),
]

CATEGORIES = {
    "binders": "Cement and Dry Mixes",
    "drywall": "Plasterboard and Profiles",
    "insulation": "Insulation and Waterproofing",
    "services": "Services",
}

# product names: Bulgarian wording in i18n/bg.po, for the documents of Bulgarian customers
PRODUCT_NAMES = {
    "VC-CEM42": _lt("Velcem CEM II 42.5 cement, 25 kg bag"),
    "VC-CEM32": _lt("Velcem CEM II 32.5 cement, 25 kg bag"),
    "MX-TA25": _lt("Mixtera TA-25 tile adhesive, 25 kg"),
    "MX-GP30": _lt("Mixtera GP-30 gypsum plaster, 30 kg"),
    "MX-SL20": _lt("Mixtera SL-20 self-levelling screed, 25 kg"),
    "HY-FLX": _lt("Hydrava Flex waterproofing membrane, 20 kg"),
    "GS-STD12": _lt("Gipsaro standard plasterboard 12.5 mm, 1200 x 2500 mm"),
    "GS-H2O12": _lt("Gipsaro moisture-resistant plasterboard 12.5 mm, 1200 x 2500 mm"),
    "PF-CW50": _lt("Profilen CW 50 stud profile, 3 m"),
    "PF-UW50": _lt("Profilen UW 50 track profile, 3 m"),
    "PF-CD60": _lt("Profilen CD 60 ceiling profile, 3 m"),
    "IS-EPS10": _lt("Isolva EPS 80 facade insulation board, 100 mm"),
    "IS-MW50": _lt("Isolva mineral wool roll, 50 mm, 12 m2"),
    "SRV-TRK": _lt("Truck delivery within Sofia"),
    "SRV-CRN": _lt("Crane unloading"),
}
PRODUCTS = [
    # code, category, unit, cost, price
    ("VC-CEM42", "binders", "unit", 5.10, 7.20),
    ("VC-CEM32", "binders", "unit", 4.60, 6.40),
    ("MX-TA25", "binders", "unit", 6.80, 10.90),
    ("MX-GP30", "binders", "unit", 7.40, 11.80),
    ("MX-SL20", "binders", "unit", 9.90, 15.50),
    ("HY-FLX", "insulation", "unit", 24.00, 38.00),
    ("GS-STD12", "drywall", "unit", 4.90, 7.80),
    ("GS-H2O12", "drywall", "unit", 7.10, 11.20),
    ("PF-CW50", "drywall", "unit", 2.40, 3.90),
    ("PF-UW50", "drywall", "unit", 2.00, 3.30),
    ("PF-CD60", "drywall", "unit", 2.30, 3.70),
    ("IS-EPS10", "insulation", "m2", 4.10, 6.50),
    ("IS-MW50", "insulation", "unit", 18.00, 27.50),
]
SERVICES = [
    # code, cost, price
    ("SRV-TRK", 25.00, 45.00),
    ("SRV-CRN", 30.00, 60.00),
]

RECEIPTS = [
    # key, supplier, days ago, supplier invoice number, lines (code, quantity)
    ("velcem", "velcem", 95, "0000004127", [("VC-CEM42", 1200), ("VC-CEM32", 600)]),
    ("mixtera", "mixtera", 94, "0000018734", [("MX-TA25", 400), ("MX-GP30", 300), ("MX-SL20", 160), ("HY-FLX", 60)]),
    ("gipsaro", "gipsaro", 93, "0000002291", [("GS-STD12", 700), ("GS-H2O12", 300)]),
    ("profilen", "profilen", 92, "0000009316", [("PF-CW50", 900), ("PF-UW50", 400), ("PF-CD60", 500)]),
    # intra-Community acquisition: VAT charged by the company itself, protocol under Art. 117
    ("isolva", "isolva", 13, "RE-2026-01873", [("IS-EPS10", 900), ("IS-MW50", 120)]),
    ("profilen_cash", "profilen", 2, "0000009587", [("PF-CD60", 60)]),
]

SALES = [
    # key, customer, days ago, salesperson, lines (code, quantity), state after the sales step
    ("kranbuild_1", "kranbuild", 75, "salesperson", [("VC-CEM42", 200), ("MX-TA25", 80), ("MX-GP30", 60)], "sale"),
    ("tundzha_1", "tundzha", 62, "salesperson",
     [("GS-STD12", 120), ("PF-CW50", 160), ("PF-UW50", 60), ("SRV-TRK", 1)], "sale"),
    ("kranbuild_2", "kranbuild", 50, "sales_manager",
     [("GS-STD12", 150), ("GS-H2O12", 40), ("PF-CW50", 180), ("PF-UW50", 70)], "sale"),
    ("stenata_1", "stenata", 35, "salesperson", [("GS-STD12", 90), ("PF-CD60", 120), ("MX-GP30", 40)], "sale"),
    ("belmarin_1", "belmarin", 26, "sales_manager", [("VC-CEM42", 400), ("MX-SL20", 80), ("HY-FLX", 20)], "sale"),
    # confirmed on the customer's promise to pay; its delivery waits for the credit stop
    ("kranbuild_3", "kranbuild", 20, "salesperson", [("VC-CEM32", 150), ("MX-TA25", 60)], "sale"),
    ("danubia_1", "danubia", 18, "sales_manager", [("GS-H2O12", 200), ("PF-CW50", 240)], "sale"),
    ("tundzha_2", "tundzha", 15, "salesperson", [("MX-TA25", 50), ("HY-FLX", 12), ("SRV-CRN", 1)], "sale"),
    ("belmarin_2", "belmarin", 12, "sales_manager", [("IS-EPS10", 300), ("MX-TA25", 40)], "sale"),
    ("iskra_1", "iskra", 9, "salesperson", [("VC-CEM42", 40), ("MX-GP30", 15)], "sale"),
    # over the credit limit: released by the chief accountant in the credit stop step
    ("belmarin_3", "belmarin", 6, "sales_manager", [("IS-MW50", 40), ("GS-STD12", 60)], "draft"),
    # change its pricelist to see the prices follow
    ("tundzha_3", "tundzha", 3, "salesperson", [("GS-STD12", 80), ("PF-CW50", 100), ("PF-UW50", 40)], "sent"),
    ("belmarin_4", "belmarin", 2, "sales_manager", [("VC-CEM42", 300), ("IS-EPS10", 200)], "sent"),
    ("kranbuild_4", "kranbuild", 1, "salesperson", [("MX-SL20", 60), ("HY-FLX", 10)], "draft"),
    ("iskra_2", "iskra", 1, "salesperson", [("VC-CEM32", 30), ("PF-CD60", 40)], "sale"),
    ("private_1", "private", 0, "salesperson", [("VC-CEM42", 10), ("MX-TA25", 4)], "sale"),
    ("stenata_2", "stenata", 0, "salesperson", [("GS-H2O12", 30), ("PF-CW50", 40)], "draft"),
]

# order -> days ago the goods left the warehouse
DELIVERIES = {
    "kranbuild_1": 74, "tundzha_1": 61, "kranbuild_2": 49, "stenata_1": 34, "belmarin_1": 25,
    "danubia_1": 17, "tundzha_2": 14, "belmarin_2": 11, "iskra_1": 9, "iskra_2": 1, "private_1": 0,
}

# invoices and the credit note in the order of their dates: one 10-digit series
DOCUMENTS = [
    # kind, order, days ago
    ("invoice", "kranbuild_1", 74),
    ("invoice", "tundzha_1", 61),
    ("invoice", "kranbuild_2", 49),
    ("invoice", "stenata_1", 34),
    ("invoice", "belmarin_1", 25),
    ("credit_note", "stenata_1", 20),
    ("invoice", "danubia_1", 17),
    ("invoice", "tundzha_2", 14),
    ("invoice", "belmarin_2", 11),
    ("invoice", "iskra_1", 9),
    ("invoice", "iskra_2", 1),
    ("invoice", "private_1", 0),
]
FIRST_INVOICE_NUMBER = "0000000001"

PAYMENTS = [
    # documents (order keys for invoices, receipt keys for bills), journal, days ago, share of the residual
    (["bill:velcem"], "bank", 80, 1.0),
    (["bill:mixtera"], "bank", 70, 1.0),
    (["bill:gipsaro"], "bank", 65, 1.0),
    (["bill:profilen"], "bank", 60, 1.0),
    (["invoice:tundzha_1"], "bank", 50, 1.0),
    (["invoice:kranbuild_2"], "bank", 25, 0.5),
    # the customer pays the invoice less the credit note
    (["invoice:stenata_1", "credit_note:stenata_1"], "bank", 10, 1.0),
    (["invoice:iskra_1"], "cash", 9, 1.0),
    (["invoice:tundzha_2"], "bank", 5, 1.0),
    (["bill:profilen_cash"], "cash", 1, 1.0),
    (["invoice:iskra_2"], "cash", 1, 1.0),
    (["invoice:private_1"], "cash", 0, 1.0),
]
OPENING_BALANCE = {"cash": 1800.0, "bank": 48000.0}

# physical inventory of today: product code -> difference found
INVENTORY = {"VC-CEM42": -3, "GS-STD12": -2}


def bg_vat(first_eight):
    """Bulgarian VAT number: BG + the 9-digit EIK."""
    return "BG" + first_eight + str(eik_check_digit(first_eight))


def de_vat(first_eight):
    return "DE" + first_eight + mod_11_10.calc_check_digit(first_eight)


def ro_vat(number):
    return "RO" + number + ro_cui.calc_check_digit(number)


def iban(country, bban):
    """IBAN with its check digits (ISO 13616)."""
    digits = "".join(str(int(char, 36)) for char in bban + country + "00")
    return "%s%02d%s" % (country, 98 - int(digits) % 97, bban)


VAT_NUMBERS = {"BG": bg_vat, "DE": de_vat, "RO": ro_vat}


class BgDistributionDemoSeed(models.AbstractModel):
    _name = "bg.distribution.demo.seed"
    _description = "Bulgarian Distribution Demo Data"

    @api.model
    def run(self, demo_login=None, demo_password=None):
        """Load the demo data. ``demo_login`` / ``demo_password`` add a shared demo user."""
        admin = self.env.ref("base.user_admin")
        env = self.env(user=admin.id, su=True, context=dict(self.env.context, **CONTEXT))
        _Builder(env, demo_login, demo_password).build()
        return True


class _Builder:
    """Creates the demo records; one ``_step_*`` method per area."""

    STEPS = [
        "languages", "company", "users", "settings", "journals", "invoice_labels", "partners", "catalog",
        "pricelists", "warehouse", "receipts", "sales", "deliveries", "invoices", "payments", "inventory",
        "credit_stop", "finish",
    ]

    def __init__(self, env, demo_login=None, demo_password=None):
        self.env = env
        self.demo_login = demo_login
        self.demo_password = demo_password
        self.today = fields.Date.context_today(env["res.partner"])
        self.users, self.partners, self.products, self.categories, self.pricelists = {}, {}, {}, {}, {}
        self.journals, self.receipts, self.bills, self.orders, self.invoices = {}, {}, {}, {}, {}
        self.credit_notes = {}
        self.warehouse = env["stock.warehouse"]
        self.bank_account = env["res.partner.bank"]

    def build(self):
        for step in self.STEPS:
            started = time.monotonic()
            getattr(self, "_step_" + step)()
            self.env.flush_all()
            _logger.info("bg demo: %s done in %.1f s", step, time.monotonic() - started)

    # ------------------------------------------------------------------ helpers
    @property
    def company(self):
        return self.env.company

    def ref(self, xmlid):
        return self.env.ref(xmlid, raise_if_not_found=False)

    def chart_ref(self, xmlid):
        """A record of the company's chart of accounts (tax, account, fiscal position)."""
        return self.env["account.chart.template"].with_company(self.company).ref(xmlid, raise_if_not_found=False)

    def groups(self, xmlids):
        groups = self.env["res.groups"]
        for xmlid in xmlids:
            group = self.ref(xmlid)
            if group:
                groups |= group
            else:
                _logger.warning("bg demo: group %s not found", xmlid)
        return groups

    def days(self, count):
        """The date ``count`` days from today (negative = in the past)."""
        return self.today + timedelta(days=count)

    def moment(self, days_ago, hour=9, minute=0):
        """A naive UTC datetime ``days_ago`` days before today, at the given hour."""
        day = self.today - timedelta(days=days_ago)
        return datetime(day.year, day.month, day.day, hour, minute)

    def text(self, term, lang="en_US"):
        """A term of this file in a language: the English source, or its wording from i18n/bg.po."""
        return self.env(context=dict(self.env.context, lang=lang))._(term)

    def translate(self, record, field, term):
        """English value of a translatable field, with its Bulgarian translation.

        Bulgarian goes first: on a database created in another language en_US is
        not active, and then Odoo copies a value written in any language to en_US
        as well. The English value is written afterwards in every other language.
        """
        record.with_context(lang="bg_BG").write({field: self.text(term, "bg_BG")})
        english = self.text(term)
        other_langs = [code for code, _name in self.env["res.lang"].get_installed() if code not in ("en_US", "bg_BG")]
        for lang in ["en_US", *other_langs]:
            record.with_context(lang=lang).write({field: english})

    def validate(self, picking, days_ago, hour=14):
        """Reserve, pick everything and validate, then date the transfer ``days_ago`` days back."""
        picking.action_assign()
        short = picking.move_ids.filtered(lambda move: move.quantity < move.product_uom_qty)
        if short:
            _logger.warning("bg demo: %s is short of %s", picking.name,
                            ", ".join(short.product_id.mapped("display_name")))
        picking.move_ids.picked = True
        result = picking.with_context(
            skip_backorder=True, picking_ids_not_to_backorder=picking.ids, skip_sms=True,
        ).button_validate()
        if isinstance(result, dict):
            raise UserError("Validating %s opened %s" % (picking.name, result.get("res_model")))
        when = self.moment(days_ago, hour)
        picking.date_done = when
        picking.move_ids.write({"date": when})
        picking.move_ids.move_line_ids.write({"date": when})

    def document(self, ref):
        """An invoice, credit note or bill from a "kind:key" reference of PAYMENTS."""
        kind, key = ref.split(":")
        return {"invoice": self.invoices, "credit_note": self.credit_notes, "bill": self.bills}[kind][key]

    # ------------------------------------------------------------------ company and people
    def _step_languages(self):
        """Bulgarian for the documents of Bulgarian partners; the users work in English."""
        langs = self.env["res.lang"].with_context(active_test=False).search([("code", "in", ("bg_BG", "en_GB"))])
        self.env["base.language.install"].create({"lang_ids": [(6, 0, langs.ids)]}).lang_install()

    def _step_company(self):
        company = self.company
        if company.country_id.code != "BG" or company.chart_template != "bg":
            raise UserError("The demo needs a database created with --country BG (Bulgarian chart of accounts).")
        company.write(dict(
            COMPANY, zip=False, phone=False, website=False, email="office@" + EMAIL_DOMAIN,
            vat=bg_vat(COMPANY_EIK),
        ))
        with file_open("bg_distribution_demo/static/img/company_logo.png", "rb") as logo:
            company.write({"logo": base64.b64encode(logo.read()),
                           "primary_color": "#b4532a", "secondary_color": "#2e3a46"})
        # the company's own documents (cash book, VAT protocol) are printed in Bulgarian
        company.partner_id.write({"lang": "bg_BG", "bg_mol": COMPANY_MOL})
        if company.currency_id.name != "EUR":
            _logger.warning("bg demo: the company currency is %s, not EUR", company.currency_id.name)
        bank_name, bic = BANK
        bank = self.env["res.bank"].create({"name": bank_name, "bic": bic, "country": company.country_id.id})
        self.bank_account = self.env["res.partner.bank"].create({
            "acc_number": iban("BG", BANK_BBAN),
            "bank_id": bank.id,
            "partner_id": company.partner_id.id,
            "allow_out_payment": True,
        })

    def lang(self):
        codes = self.env["res.lang"].search([("active", "=", True)]).mapped("code")
        return "en_GB" if "en_GB" in codes else "en_US"

    def user(self, key, name, login, job, xmlids, password=None):
        Users = self.env["res.users"].with_context(no_reset_password=True)
        vals = {
            "name": name, "login": login, "email": "%s@%s" % (login, EMAIL_DOMAIN),
            "group_ids": [(6, 0, self.groups(["base.group_user"] + xmlids).ids)],
            "company_id": self.company.id, "company_ids": [(6, 0, self.company.ids)],
            "tz": TZ, "lang": self.lang(),
            "password": password or secrets.token_urlsafe(24),
        }
        user = Users.search([("login", "=", login)], limit=1)
        if user:
            user.write(vals)
        else:
            user = Users.create(vals)
        user.partner_id.function = job
        self.users[key] = user
        return user

    def _step_users(self):
        for key, name, login, job, xmlids in STAFF:
            self.user(key, name, login, job, xmlids)
        if self.demo_login:
            name, job = DEMO_USER
            self.user("demo", name, self.demo_login, job, DEMO_GROUPS, self.demo_password)
        self.ref("base.user_admin").write({"tz": TZ, "lang": self.lang()})
        team = self.ref("sales_team.team_sales_department")
        if team:
            members = [self.users[key] for key in ("sales_manager", "salesperson", "accountant", "demo")
                       if key in self.users]
            team.write({
                "name": "Trade Sales",
                "user_id": self.users["sales_manager"].id,
                "member_ids": [(4, user.id) for user in members],
            })

    def _step_settings(self):
        Settings = self.env["res.config.settings"]
        wanted = {
            "group_product_pricelist": True,
            "group_uom": True,
            "account_use_credit_limit": True,
            "display_invoice_amount_total_words": True,
        }
        Settings.create({key: value for key, value in wanted.items() if key in Settings._fields}).execute()

    # ------------------------------------------------------------------ accounting
    def _step_journals(self):
        company = self.company
        Journal = self.env["account.journal"]

        def journal(journal_type):
            return Journal.search([("type", "=", journal_type), ("company_id", "=", company.id)], limit=1)

        sale, purchase, cash, bank = (journal(t) for t in ("sale", "purchase", "cash", "bank"))
        if not cash:
            # Odoo 19 charts come with a bank journal only
            cash = Journal.create({"name": self.text(CASH_DESK), "type": "cash", "code": "CSH1",
                                   "company_id": company.id})
            # its new account is named after it, and the cash orders print that name
            self.translate(cash.default_account_id, "name", CASH_DESK)
        misc = Journal.search([("code", "=", "MISC"), ("company_id", "=", company.id)], limit=1) or journal("general")
        # invoices and credit notes share one series of 10-digit numbers
        sale.refund_sequence = False
        self.translate(cash, "name", CASH_DESK)
        self.translate(bank, "name", CURRENT_ACCOUNT)
        bank.bank_account_id = self.bank_account
        # payments go straight to the cash desk and the bank account, without outstanding accounts
        for money_journal in cash | bank:
            method_lines = money_journal.inbound_payment_method_line_ids | money_journal.outbound_payment_method_line_ids
            method_lines.payment_account_id = money_journal.default_account_id
        self.journals = {"sale": sale, "purchase": purchase, "cash": cash, "bank": bank, "misc": misc}

        equity = self.chart_ref("l10n_bg_122") or self.env["account.account"].search([
            *self.env["account.account"]._check_company_domain(company), ("account_type", "=", "equity"),
        ], limit=1)
        lines = [(0, 0, {
            "account_id": self.journals[key].default_account_id.id, "name": "Opening balance", "debit": amount,
        }) for key, amount in OPENING_BALANCE.items()]
        lines.append((0, 0, {
            "account_id": equity.id, "name": "Opening balance", "credit": sum(OPENING_BALANCE.values()),
        }))
        opening = self.env["account.move"].create({
            "move_type": "entry", "journal_id": misc.id, "date": self.days(-100), "ref": "Opening balance",
            "line_ids": lines,
        })
        opening.action_post()

    def _step_invoice_labels(self):
        """Bulgarian tax labels and payment term notes for the standard invoice and the portal.

        The chart of accounts has Bulgarian tax descriptions but English labels
        only, and the notes of the payment terms are English only; the
        Bulgarian form does not print them, the standard invoice does.
        """
        Tax = self.env["account.tax"]
        for tax in Tax.search([*Tax._check_company_domain(self.company), ("type_tax_use", "=", "sale")]):
            label = html2plaintext(tax.with_context(lang="bg_BG").description or "").strip()
            if label and tax.invoice_label:
                tax.update_field_translations("invoice_label", {"bg_BG": label})

        note_field = self.env["account.payment.term"]._fields["note"]
        for key in ("immediate", "15days", "30days"):
            term = self.ref("account.account_payment_term_" + key)
            english = term.with_context(lang="en_US") if term else None
            if not english or not english.note:
                continue
            source = self.text(PAYMENT_TERMS_NOTE) % english.name
            wording = self.text(PAYMENT_TERMS_NOTE, "bg_BG") % term.with_context(lang="bg_BG").name
            translations = {old: old.replace(source, wording) for old in note_field.get_trans_terms(english.note)
                            if source in old}
            if translations:
                term.update_field_translations("note", {"bg_BG": translations})

    def _step_partners(self):
        Partner = self.env["res.partner"]
        Country = self.env["res.country"]
        terms = {
            "immediate": self.ref("account.account_payment_term_immediate"),
            "15": self.ref("account.account_payment_term_15days"),
            "30": self.ref("account.account_payment_term_30days"),
        }
        for key, name, city, country, number, lang, term, mol, limit in CUSTOMERS:
            partner = Partner.create({
                "name": name, "is_company": True, "city": city, "customer_rank": 1, "lang": lang,
                "country_id": Country.search([("code", "=", country)], limit=1).id,
                "vat": VAT_NUMBERS[country](number), "bg_mol": mol,
                "email": "office@%s.example" % key,
                "property_payment_term_id": terms[term].id if terms[term] else False,
            })
            if limit:
                partner.with_company(self.company).credit_limit = limit
            self.partners[key] = partner
        key, name, city = PRIVATE_CUSTOMER
        self.partners[key] = Partner.create({
            "name": name, "city": city, "customer_rank": 1, "lang": "bg_BG",
            "country_id": self.company.country_id.id,
            "property_payment_term_id": terms["immediate"].id if terms["immediate"] else False,
        })
        for key, name, city, country, number, lang, mol in SUPPLIERS:
            self.partners[key] = Partner.create({
                "name": name, "is_company": True, "city": city, "supplier_rank": 1, "lang": lang,
                "country_id": Country.search([("code", "=", country)], limit=1).id,
                "vat": VAT_NUMBERS[country](number), "bg_mol": mol,
                "email": "sales@%s.example" % key,
            })

    # ------------------------------------------------------------------ catalog
    def _step_catalog(self):
        Category = self.env["product.category"]
        parent = Category.create({"name": "Building Materials"})
        for key, name in CATEGORIES.items():
            self.categories[key] = Category.create({"name": name, "parent_id": parent.id})
        uoms = {"unit": self.ref("uom.product_uom_unit"), "m2": self.ref("uom.product_uom_square_meter")}
        Template = self.env["product.template"]
        for code, categ, uom, cost, price in PRODUCTS:
            template = Template.create({
                "name": self.text(PRODUCT_NAMES[code]), "default_code": code, "type": "consu", "is_storable": True,
                "categ_id": self.categories[categ].id, "uom_id": (uoms[uom] or uoms["unit"]).id,
                "standard_price": cost, "list_price": price,
            })
            self.translate(template, "name", PRODUCT_NAMES[code])
            self.products[code] = template.product_variant_id
        for code, cost, price in SERVICES:
            template = Template.create({
                "name": self.text(PRODUCT_NAMES[code]), "default_code": code, "type": "service",
                "categ_id": self.categories["services"].id, "standard_price": cost, "list_price": price,
            })
            self.translate(template, "name", PRODUCT_NAMES[code])
            self.products[code] = template.product_variant_id

    def _step_pricelists(self):
        Pricelist = self.env["product.pricelist"]
        # customers without a pricelist of their own get the first one: the list prices
        default = Pricelist.search([("company_id", "in", (False, self.company.id))], order="sequence, id", limit=1)
        if default:
            default.write({"name": "Standard Prices", "sequence": 1})
        else:
            Pricelist.create({"name": "Standard Prices", "sequence": 1, "currency_id": self.company.currency_id.id})
        for key, name, discount, sequence in (("contractors", "Contractors -5%", 5.0, 20),
                                              ("projects", "Large Projects -10%", 10.0, 30)):
            self.pricelists[key] = Pricelist.create({
                "name": name,
                "sequence": sequence,
                "currency_id": self.company.currency_id.id,
                "company_id": self.company.id,
                "item_ids": [(0, 0, {"applied_on": "3_global", "compute_price": "percentage",
                                     "percent_price": discount})],
            })
        self.partners["tundzha"].with_company(self.company).property_product_pricelist = self.pricelists["contractors"]

    # ------------------------------------------------------------------ goods received
    def _step_warehouse(self):
        self.warehouse = self.env["stock.warehouse"].search([("company_id", "=", self.company.id)], limit=1)
        self.warehouse.write({"name": "Sofia Central Warehouse", "code": "SOF"})

    def _step_receipts(self):
        Picking = self.env["stock.picking"]
        picking_type = self.warehouse.in_type_id
        supplier_location = self.ref("stock.stock_location_suppliers")
        rc_tax = self.chart_ref("l10n_bg_purchase_vat_20_ftc_ica")
        for key, supplier_key, days_ago, bill_number, lines in RECEIPTS:
            supplier = self.partners[supplier_key]
            picking = Picking.create({
                "picking_type_id": picking_type.id,
                "partner_id": supplier.id,
                "location_id": supplier_location.id,
                "location_dest_id": self.warehouse.lot_stock_id.id,
                "origin": bill_number,
                "move_ids": [(0, 0, {
                    "product_id": self.products[code].id,
                    "product_uom_qty": quantity,
                    "product_uom": self.products[code].uom_id.id,
                    "location_id": supplier_location.id,
                    "location_dest_id": self.warehouse.lot_stock_id.id,
                }) for code, quantity in lines],
            })
            picking.action_confirm()
            self.validate(picking, days_ago, hour=8)
            self.receipts[key] = picking

            foreign = supplier.country_id.code != "BG"
            bill = self.env["account.move"].create({
                "move_type": "in_invoice",
                "partner_id": supplier.id,
                "invoice_date": self.days(-days_ago),
                "ref": bill_number,
                "invoice_line_ids": [(0, 0, {
                    "product_id": self.products[code].id,
                    "quantity": quantity,
                    "price_unit": self.products[code].standard_price,
                    **({"tax_ids": [(6, 0, rc_tax.ids)]} if foreign and rc_tax else {}),
                }) for code, quantity in lines],
            })
            bill.action_post()
            self.bills[key] = bill

    # ------------------------------------------------------------------ sales
    def _step_sales(self):
        Order = self.env["sale.order"]
        icd_tax = self.chart_ref("l10n_bg_sale_vat_0_icd")
        for key, customer, days_ago, user_key, lines, state in SALES:
            partner = self.partners[customer]
            order = Order.create({
                "partner_id": partner.id,
                "user_id": self.users[user_key].id,
                "date_order": self.moment(days_ago, 8, 30),
                "order_line": [(0, 0, {"product_id": self.products[code].id, "product_uom_qty": quantity})
                               for code, quantity in lines],
            })
            if partner.country_id.code != "BG" and icd_tax:
                # intra-Community supply: 0 %, with the legal ground printed on the invoice
                order.order_line.tax_ids = icd_tax
            if state == "sale":
                order.action_confirm()
            elif state == "sent":
                order.state = "sent"
            order.date_order = self.moment(days_ago, 8, 30)
            self.orders[key] = order

    def _step_deliveries(self):
        for key, days_ago in sorted(DELIVERIES.items(), key=lambda item: -item[1]):
            for picking in self.orders[key].picking_ids.filtered(lambda p: p.state not in ("done", "cancel")):
                self.validate(picking, days_ago)

    def _step_invoices(self):
        numbered = bool(self.env["account.move"].search_count([
            ("journal_id", "=", self.journals["sale"].id), ("state", "=", "posted"),
        ]))
        for kind, key, days_ago in DOCUMENTS:
            if kind == "invoice":
                move = self.orders[key]._create_invoices()
                move.invoice_date = self.days(-days_ago)
            else:
                move = self._credit_note(self.invoices[key], days_ago)
            if not numbered:
                move.name = FIRST_INVOICE_NUMBER
                numbered = True
            move.action_post()
            (self.invoices if kind == "invoice" else self.credit_notes)[key] = move

    def _credit_note(self, invoice, days_ago):
        """Credit note for the plasterboard sheets returned damaged, with its reason in the customer's language."""
        reason = self.text(RETURN_REASON, invoice.partner_id.lang or "en_US")
        reversal = self.env["account.move.reversal"].with_context(
            active_model="account.move", active_ids=invoice.ids,
        ).create({"date": self.days(-days_ago), "reason": reason, "journal_id": invoice.journal_id.id})
        reversal.refund_moves()
        refund = reversal.new_move_ids
        board = self.products["GS-STD12"]
        commands = [(1, line.id, {"quantity": 10}) if line.product_id == board else (2, line.id)
                    for line in refund.invoice_line_ids]
        refund.write({"invoice_line_ids": commands, "invoice_date": self.days(-days_ago)})
        return refund

    def _step_payments(self):
        for refs, journal_key, days_ago, share in PAYMENTS:
            moves = self.env["account.move"].concat(*(self.document(ref) for ref in refs))
            values = {
                "payment_date": self.days(-days_ago),
                "journal_id": self.journals[journal_key].id,
                "group_payment": True,
            }
            if share < 1.0:
                values["amount"] = self.company.currency_id.round(sum(moves.mapped("amount_residual")) * share)
            payments = self.env["account.payment.register"].with_context(
                active_model="account.move", active_ids=moves.ids,
            ).create(values)._create_payments()
            if journal_key == "cash" and refs[0].startswith("bill:"):
                # the courier of the supplier takes the money: the cash payment order names the document
                payments.bg_id_document = "999000111"

    # ------------------------------------------------------------------ stock count
    def _step_inventory(self):
        """Today's count found torn cement bags and broken boards."""
        Quant = self.env["stock.quant"].with_context(inventory_mode=True)
        quants = Quant.browse()
        for code, difference in INVENTORY.items():
            quant = Quant.search([
                ("product_id", "=", self.products[code].id),
                ("location_id", "=", self.warehouse.lot_stock_id.id),
            ], limit=1)
            if quant:
                quant.inventory_quantity = quant.quantity + difference
                quants |= quant
        if quants:
            # the default name of the adjustment ("Physical Inventory <date>") comes from l10n_bg_distribution
            self.env["stock.inventory.adjustment.name"].create({"quant_ids": [(6, 0, quants.ids)]}).action_apply()

    # ------------------------------------------------------------------ credit stop
    def _step_credit_stop(self):
        accountant = self.users["accountant"]

        # over the credit limit: the chief accountant released it, the order went out
        order = self.orders["belmarin_3"]
        order.with_user(accountant).action_bg_release_credit_stop()
        order.write({"date_order": self.moment(6, 8, 30), "bg_credit_release_date": self.moment(5, 9, 15)})
        released = order.message_ids.filtered(lambda message: message.author_id == accountant.partner_id)
        released.date = self.moment(5, 9, 15)
        for picking in order.picking_ids:
            self.validate(picking, 4)

        # overdue debt: the salesperson asked the chief accountant to release the new quotation
        order = self.orders["kranbuild_4"]
        order.with_user(self.users["salesperson"]).action_bg_request_release()

        for key in ("kranbuild_4", "belmarin_4", "kranbuild_3"):
            order = self.orders[key]
            order.invalidate_recordset(["bg_credit_stop", "bg_credit_stop_reason"])
            if not order.bg_credit_stop:
                _logger.warning("bg demo: %s is not on credit stop", order.name)

    def _step_finish(self):
        demo = self.users.get("demo")
        action = self.ref("bg_distribution_demo.action_demo_sales") or self.ref("sale.action_quotations_with_onboarding")
        if demo and action:
            demo.action_id = action.id
