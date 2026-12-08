from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import new_test_user, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon

from .common import make_eik


@tagged("post_install", "-at_install")
class TestCreditStop(AccountTestInvoicingCommon):

    @classmethod
    @AccountTestInvoicingCommon.setup_country("bg")
    def setUpClass(cls):
        super().setUpClass()
        company = cls.company_data["company"]
        same_company = {"company_id": company.id, "company_ids": [Command.set(company.ids)]}
        cls.salesman = new_test_user(
            cls.env, login="bg_salesman", groups="sales_team.group_sale_salesman_all_leads", **same_company)
        cls.accountant = new_test_user(
            cls.env, login="bg_accountant",
            groups="sales_team.group_sale_salesman_all_leads,account.group_account_manager", **same_company)
        cls.storekeeper = new_test_user(
            cls.env, login="bg_storekeeper", groups="stock.group_stock_user", **same_company)
        cls.customer = cls.env["res.partner"].create({
            "name": "Test Contractor",
            "is_company": True,
            "country_id": cls.env.ref("base.bg").id,
            "vat": "BG" + make_eik("20260101"),
        })
        cls.product = cls._create_product(name="Test cement bag", lst_price=100.0)

    def _create_order(self, user, quantity=1.0):
        return self.env["sale.order"].with_user(user).create({
            "partner_id": self.customer.id,
            "order_line": [Command.create({"product_id": self.product.id, "product_uom_qty": quantity})],
        })

    def _post_overdue_invoice(self, days=40):
        """An invoice due `days` ago.

        The payment term is needed: without one, Odoo makes a new invoice due today.
        """
        return self._create_invoice_one_line(
            price_unit=500.0,
            partner_id=self.customer,
            invoice_date=fields.Date.today() - timedelta(days=days),
            invoice_payment_term_id=self.env.ref("account.account_payment_term_immediate"),
            post=True,
        )

    def test_no_stop_without_debt(self):
        order = self._create_order(self.salesman)
        self.assertFalse(order.bg_credit_stop)
        order.action_confirm()
        self.assertEqual(order.state, "sale")

    def test_overdue_debt_blocks_confirmation(self):
        self._post_overdue_invoice()
        order = self._create_order(self.salesman)
        self.assertTrue(order.bg_credit_stop)
        self.assertIn("Overdue debt", order.bg_credit_stop_reason)
        self.assertIn("40 days ago", order.bg_credit_stop_reason)

        with self.assertRaises(UserError):
            order.action_confirm()
        self.assertEqual(order.state, "draft")
        with self.assertRaises(AccessError):
            order.action_bg_release_credit_stop()

        # the salesperson asks for a release: a to-do for a user who may release the stop
        order.action_bg_request_release()
        order.action_bg_request_release()  # asking twice gives one to-do
        releaser = order.activity_ids.user_id
        self.assertEqual(len(order.activity_ids), 1)
        self.assertTrue(releaser.has_group("l10n_bg_distribution.group_credit_stop_release"))

        order.with_user(releaser).action_bg_release_credit_stop()
        self.assertEqual(order.state, "sale")
        self.assertEqual(order.bg_credit_release_uid, releaser)
        self.assertFalse(order.bg_credit_stop)
        self.assertFalse(order.activity_ids)
        # the release is logged in the chatter, next to the closed request
        self.assertTrue(any("Credit stop released by" in body for body in order.message_ids.mapped("body")))

    def test_credit_limit(self):
        self.customer.with_company(self.company_data["company"]).credit_limit = 100.0
        order = self._create_order(self.salesman)  # 100.00 + 20 % VAT
        self.assertTrue(order.bg_credit_stop)
        self.assertIn("Credit limit", order.bg_credit_stop_reason)
        with self.assertRaises(UserError):
            order.action_confirm()

        # the chief accountant (accounting administrator) may release it: the order is confirmed
        order.with_user(self.accountant).action_bg_release_credit_stop()
        self.assertEqual(order.state, "sale")
        self.assertEqual(order.bg_credit_release_uid, self.accountant)

    def test_overdue_debt_stops_delivery(self):
        order = self._create_order(self.salesman)
        order.action_confirm()
        picking = order.picking_ids.with_user(self.storekeeper)
        self.assertEqual(len(picking), 1)

        self._post_overdue_invoice()
        order.invalidate_recordset(["bg_credit_stop", "bg_credit_stop_reason"])
        self.assertTrue(order.bg_credit_stop)
        picking.move_ids.write({"quantity": 1.0, "picked": True})
        with self.assertRaises(UserError):
            picking.button_validate()
        self.assertNotEqual(picking.state, "done")

        order.with_user(self.accountant).action_bg_release_credit_stop()
        picking.button_validate()
        self.assertEqual(picking.state, "done")
