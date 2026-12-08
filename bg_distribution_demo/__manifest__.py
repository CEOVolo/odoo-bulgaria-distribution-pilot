{
    "name": "Bulgaria - Distribution Demo Data",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "summary": "Demo data for a fictional building-materials distributor in Bulgaria: Bulgarian invoices, "
               "cash orders, a VAT protocol, the cash book and customers on credit stop",
    "description": """
Demo data for a fictional building-materials distributor in Sofia,
Vitosha Building Supplies EOOD.

Installing the module adds only the home page action of the demo user. Load the
data once on a fresh database (created with ``odoo db init <name> --country BG``)
from ``odoo shell``::

    env["bg.distribution.demo.seed"].run()
    env.cr.commit()

``run(demo_login, demo_password)`` also creates a shared demo user with sales,
invoicing and inventory rights (no settings). All dates are relative to the day
of the run. Every company, person, brand and product is invented.
""",
    "author": "KD4 Solutions",
    "license": "LGPL-3",
    "depends": ["l10n_bg_distribution", "sale_management"],
    "data": ["data/demo_actions.xml"],
    "installable": True,
    "application": False,
}
