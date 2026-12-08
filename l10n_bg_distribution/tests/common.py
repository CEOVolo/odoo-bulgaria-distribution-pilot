from odoo.addons.l10n_bg_distribution.models.bg_eik import eik_check_digit


def make_eik(first_eight):
    """A valid 9-digit EIK from any eight digits (test data, not a real company)."""
    return first_eight + str(eik_check_digit(first_eight))
