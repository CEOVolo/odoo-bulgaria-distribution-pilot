# Odoo Bulgaria Distribution Pilot

Odoo 19 modules for a wholesale distributor in Bulgaria. The standard Bulgarian localization brings the chart
of accounts and the taxes; a distributor also needs the paperwork its accountant and its customers expect:
invoices in the Bulgarian form, cash orders, VAT protocols, a cash book, and a way to stop shipping goods to
customers who do not pay.

The modules come from a pilot for a building-materials distributor and were generalized for publication. The
demo data describes an invented company: every name, product and number in it is made up.

![A Bulgarian invoice of the demo company](docs/screenshots/invoice-bg.png)

## Modules

| Module | What it does |
| --- | --- |
| `l10n_bg_distribution` | Bulgarian invoices and cash orders, VAT protocols, cash book, EIK checks and a credit stop |
| `bg_distribution_demo` | Demo data: an invented building-materials distributor in Sofia with a few weeks of trading |

## Documents and controls (`l10n_bg_distribution`)

- **Invoices in the Bulgarian form** (Art. 114 of the VAT Act), original and copy: EIK, VAT number and
  responsible person (MOL) of both parties, place of the deal, date of the taxable event, payment method
  (taken from the journal of the actual payment: cash or bank transfer), VAT per rate, bank details, the legal
  ground when no VAT is charged (intra-Community supply, export, exempt supply, reverse charge) and the amount
  in words in Bulgarian. Credit notes print the invoice they correct and the reason. Both forms are in the
  *Print* menu of an invoice.
- **Standard invoice and delivery slip completed for Bulgaria:** one date of the taxable event, the EIK and VAT
  number of both parties, labels with Bulgarian translations.
- **Amount in words in Bulgarian** for euro and lev amounts, with the right gender and the right conjunctions
  (num2words has no Bulgarian). It also fills the standard "amount in words" of Odoo invoices.
- **Cash receipt and cash payment orders** for payments in a cash journal, with their own numbering, the basis,
  the attached documents, the identity document of the recipient and the amount in words.
- **Protocol under Art. 117 of the VAT Act** for vendor bills with self-assessed VAT (intra-Community
  acquisitions, services from abroad, Art. 163a), numbered when the bill is posted.
- **Cash book and daily cash summary** for any period, per cash desk and bank account, with opening and closing
  balances.
- **EIK:** the company registry field is labelled EIK, filled in from a Bulgarian VAT number and checked by its
  check digit (9 digits, 13 for a branch); a Bulgarian VAT number must be BG followed by the EIK.
- **Credit stop.** A quotation of a customer with overdue invoices, or one that takes the customer over the
  credit limit, cannot be confirmed; a delivery of an already confirmed order is stopped by overdue invoices.
  One button asks for a release: the chief accountant gets an activity. Users of the *Release Credit Stop*
  group (every accounting administrator) release the stop on the order, and the chatter logs who and when.
- **Smaller things:** a quotation is repriced as soon as its pricelist changes; inventory adjustments get a
  dated reason in the user's language, which becomes the reference of the stock moves; the *Preview* button
  of a quotation or an invoice opens the portal page in the customer's language.

Printed documents follow the language of the partner: a customer whose language is Bulgarian gets Bulgarian
documents, while the user interface stays in the user's own language. The templates are written in English,
and the Bulgarian wording lives in `i18n/bg.po`.

![Cash receipt order](docs/screenshots/cash-order.png)

![Protocol under Art. 117 of the VAT Act](docs/screenshots/vat-protocol.png)

![Cash book of the main cash desk](docs/screenshots/cash-book.png)

![A quotation on credit stop](docs/screenshots/credit-stop.png)

## Also available for Enterprise

The pilot also extended the Bulgarian reports of Odoo Enterprise. They are not in this repository because
they need Enterprise modules:

- the VAT return printed as Appendix 13, and the sales and purchase ledgers as printed documents;
- fixes to the TXT export of the VAT ledgers for the National Revenue Agency (document numbers of vendor
  bills, protocols in the sales ledger, numbering, Windows-1251 encoding);
- the VIES declaration as a printed document;
- a Bulgarian tax calendar;
- annual financial statements.

## Installation

Odoo 19, tested on the Community edition.

1. Put the module folders on your addons path.
2. Update the apps list and install **Bulgaria - Distribution** (`l10n_bg_distribution`).
3. Activate the Bulgarian language (*Settings > Languages*) and set it on the Bulgarian partners: their
   documents then print in Bulgarian.
4. Fill in the EIK and the MOL of the company. The Bulgarian chart creates a bank journal only: create a cash
   journal for the cash orders and the cash book.
5. Give the *Release Credit Stop* group to whoever may release a credit stop. Credit limits need the
   *Sales Credit Limit* option of the invoicing settings.

Dependencies are standard Odoo modules: `l10n_bg` and `sale_stock`; the demo module adds `sale_management`.
No OCA or other third-party modules are needed.

## Demo data

The demo module loads nothing on install. Run the seed once on a fresh database:

```bash
odoo db init bg-demo --country BG --language en_GB
odoo -d bg-demo -i bg_distribution_demo --stop-after-init
echo 'env["bg.distribution.demo.seed"].run(demo_login="demo", demo_password="demo"); env.cr.commit()' \
    | odoo shell -d bg-demo --no-http
```

The seed creates *Vitosha Building Supplies EOOD* in Sofia (euro, Bulgarian chart of accounts) with:

- staff with their own rights: a head of sales, a sales representative, a chief accountant who can release
  the credit stop, a warehouse manager, and, when a login is given, a shared demo user who sees sales,
  inventory, invoicing and the cash reports but has no administration rights and cannot release a credit stop;
- Bulgarian customers and suppliers with valid EIK and VAT numbers, a private customer, a Romanian customer
  (intra-Community supply at zero rate) and a German supplier (self-assessed VAT and a protocol);
- building materials of invented brands, pricelists for contractors and large projects, stock from receipts
  and an inventory adjustment;
- quotations, confirmed and delivered orders, posted invoices and a credit note in Bulgarian, payments by
  bank and in cash with cash orders, opening balances of the bank account and the cash desk;
- the credit stop in all its states: a quotation waiting for release, an order released by the chief
  accountant, a delivery on hold, and a customer over its credit limit.

Dates are relative to the day of the run, so the data always looks current. Without arguments the seed
creates no demo user.

## Tests

```bash
odoo -d bg-test -i l10n_bg_distribution --test-enable --test-tags=/l10n_bg_distribution --stop-after-init
```

The tests cover the amount in words, the EIK check, the credit stop with its release, and the rendering of the
invoice (in Bulgarian and in English), the cash order, the cash book, the daily summary and the VAT protocol.

## License

LGPL-3, see [LICENSE](LICENSE).
