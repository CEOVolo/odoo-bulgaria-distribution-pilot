from stdnum.bg import vat as stdnum_bg_vat

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

from odoo.addons.l10n_bg_distribution.models.bg_eik import is_valid_eik

from .common import make_eik


@tagged("post_install", "-at_install")
class TestEik(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.bulgaria = cls.env.ref("base.bg")

    def test_check_digit(self):
        for first_eight in ("10000000", "12345678", "20260001", "99990000"):
            eik = make_eik(first_eight)
            self.assertTrue(is_valid_eik(eik))
            self.assertTrue(is_valid_eik("BG" + eik))
            self.assertTrue(is_valid_eik(eik[:3] + " " + eik[3:]))
            for digit in "0123456789":
                if digit != eik[-1]:
                    self.assertFalse(is_valid_eik(first_eight + digit))
        self.assertFalse(is_valid_eik("12345"))
        self.assertFalse(is_valid_eik("ABCDEFGHI"))
        self.assertFalse(is_valid_eik(""))

    def test_same_as_stdnum(self):
        """The check digit agrees with python-stdnum, which Odoo uses to validate VAT numbers."""
        for start in range(0, 10 ** 8, 1234567):
            eik = make_eik("%08d" % start)
            self.assertTrue(stdnum_bg_vat.is_valid("BG" + eik), eik)

    def test_branch_eik(self):
        """A 13-digit EIK has exactly one valid last digit."""
        prefix = make_eik("20260001") + "001"
        valid = [digit for digit in "0123456789" if is_valid_eik(prefix + digit)]
        self.assertEqual(len(valid), 1)
        self.assertFalse(is_valid_eik("1" + prefix[1:] + valid[0]))

    def test_partner_eik_from_vat(self):
        eik = make_eik("20260002")
        partner = self.env["res.partner"].create({
            "name": "Test Company",
            "is_company": True,
            "country_id": self.bulgaria.id,
            "vat": "BG" + eik,
        })
        self.assertEqual(partner.company_registry, eik)
        self.assertEqual(partner.company_registry_label, "EIK")

    def test_partner_wrong_eik(self):
        eik = make_eik("20260003")
        wrong = eik[:8] + str((int(eik[8]) + 1) % 10)
        with self.assertRaises(ValidationError):
            self.env["res.partner"].create({
                "name": "Test Company",
                "is_company": True,
                "country_id": self.bulgaria.id,
                "company_registry": wrong,
            })

    def test_partner_vat_must_match_eik(self):
        with self.assertRaises(ValidationError):
            self.env["res.partner"].create({
                "name": "Test Company",
                "is_company": True,
                "country_id": self.bulgaria.id,
                "vat": "BG" + make_eik("20260004"),
                "company_registry": make_eik("20260005"),
            })

    def test_foreign_partner_not_checked(self):
        partner = self.env["res.partner"].create({
            "name": "Test Foreign Company",
            "is_company": True,
            "country_id": self.env.ref("base.de").id,
            "company_registry": "HRB 12345",
        })
        self.assertEqual(partner.company_registry, "HRB 12345")
