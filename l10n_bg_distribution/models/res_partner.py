from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .bg_eik import compact_eik, is_valid_eik


class ResPartner(models.Model):
    _inherit = "res.partner"

    bg_mol = fields.Char(
        string="Responsible Person (MOL)",
        help="Person legally responsible for the company (MOL). Bulgarian invoices print it for both parties.",
    )

    def _get_company_registry_labels(self):
        labels = super()._get_company_registry_labels()
        labels["BG"] = self.env._("EIK")
        return labels

    @api.depends("vat", "country_id")
    def _compute_company_registry(self):
        # A Bulgarian legal entity has the VAT number "BG" + its 9-digit EIK,
        # so the EIK is filled in from the VAT number.
        super()._compute_company_registry()
        for partner in self.filtered(lambda p: p.country_id.code == "BG" and p.vat):
            vat_country, vat_number = self._split_vat(partner.vat)
            if vat_country in ("BG", "") and len(vat_number) == 9 and is_valid_eik(vat_number):
                partner.company_registry = vat_number

    @api.constrains("company_registry", "vat", "country_id")
    def _check_bg_eik(self):
        for partner in self:
            if partner.country_id.code != "BG" or not partner.company_registry:
                continue
            eik = compact_eik(partner.company_registry)
            if not is_valid_eik(eik):
                raise ValidationError(self.env._(
                    "The EIK %(eik)s of %(partner)s is not valid: it must have 9 digits "
                    "(13 for a branch) and a correct check digit.",
                    eik=partner.company_registry, partner=partner.display_name,
                ))
            vat_country, vat_number = self._split_vat(partner.vat or "")
            if vat_country == "BG" and len(vat_number) == 9 and vat_number != eik[:9]:
                raise ValidationError(self.env._(
                    "The VAT number %(vat)s of %(partner)s does not match its EIK %(eik)s: "
                    "the VAT number of a Bulgarian company is BG followed by the EIK.",
                    vat=partner.vat, partner=partner.display_name, eik=partner.company_registry,
                ))


class ResCompany(models.Model):
    _inherit = "res.company"

    bg_mol = fields.Char(related="partner_id.bg_mol", readonly=False)
