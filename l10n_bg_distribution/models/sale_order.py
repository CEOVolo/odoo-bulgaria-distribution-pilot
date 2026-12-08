"""Credit stop: no new orders and no deliveries for customers with overdue debt.

Building contractors buy on credit, and a distributor loses money less on
prices than on goods shipped to a customer who already owes. When an order is
confirmed, two things are checked: overdue invoices of the customer, and
whether the debt together with this order goes over the credit limit of the
customer. A delivery of an already confirmed order is stopped by overdue debt
only.

The stop is released on the order by a user of the "Release Credit Stop"
group (implied by the accounting administrator), and the release is logged in
the chatter: who and when. Other users ask for a release with one button,
which schedules an activity for the people who can release it.
"""
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_amount, format_date, format_datetime


def bg_can_release_credit_stop(env):
    """Superuser mode and the settings administrator pass first; then the release group."""
    if env.su or env.user._is_superuser() or env.user.has_group("base.group_system"):
        return True
    return env.user.has_group("l10n_bg_distribution.group_credit_stop_release")


class SaleOrder(models.Model):
    _inherit = "sale.order"

    bg_credit_stop = fields.Boolean(
        string="Credit Stop", compute="_compute_bg_credit_stop",
        help="The customer has overdue invoices or goes over the credit limit with this order: "
             "only a user allowed to release the credit stop can confirm it.",
    )
    bg_credit_stop_reason = fields.Text(string="Credit Stop Reason", compute="_compute_bg_credit_stop")
    bg_credit_release_uid = fields.Many2one("res.users", string="Credit Stop Released By", readonly=True, copy=False)
    bg_credit_release_date = fields.Datetime(string="Credit Stop Released On", readonly=True, copy=False)
    bg_credit_release_text = fields.Char(string="Credit Stop Release", compute="_compute_bg_credit_release_text")

    # ------------------------------------------------------------- pricelist

    @api.onchange("pricelist_id")
    def _bg_onchange_pricelist_recompute(self):
        """Changing the pricelist of a quotation reprices its lines at once.

        Standard Odoo only shows an "Update Prices" button and waits for a click;
        users read that as "I changed the pricelist and nothing happened".
        """
        if self.state not in ("draft", "sent") or not self.order_line:
            return
        if self._origin and self._origin.pricelist_id == self.pricelist_id:
            return
        self._recompute_prices()
        self.show_update_pricelist = False

    # ----------------------------------------------------------- credit stop

    @api.depends("bg_credit_release_uid", "bg_credit_release_date")
    @api.depends_context("lang", "tz")
    def _compute_bg_credit_release_text(self):
        for order in self:
            if not order.bg_credit_release_uid:
                order.bg_credit_release_text = False
                continue
            order.bg_credit_release_text = self.env._(
                "Credit stop released by %(user)s on %(date)s.",
                user=order.bg_credit_release_uid.name,
                date=format_datetime(self.env, order.bg_credit_release_date, dt_format="short"),
            )

    def _bg_credit_stop_reasons(self, include_order_amount=True):
        """Reasons to stop the order, as a list of lines; empty when there is no stop."""
        self.ensure_one()
        partner = self.partner_id.commercial_partner_id
        if not partner:
            return []
        company = self.company_id or self.env.company
        currency = company.currency_id
        today = fields.Date.context_today(self)
        reasons = []

        overdue_lines = self.env["account.move.line"].sudo().search([
            ("partner_id", "=", partner.id),
            ("company_id", "=", company.id),
            ("account_id.account_type", "=", "asset_receivable"),
            ("parent_state", "=", "posted"),
            ("reconciled", "=", False),
            ("amount_residual", ">", 0),
            ("date_maturity", "<", today),
        ])
        overdue = sum(overdue_lines.mapped("amount_residual"))
        if not currency.is_zero(overdue):
            oldest = min(overdue_lines.mapped("date_maturity"))
            reasons.append(self.env._(
                "Overdue debt %(amount)s: the oldest invoice was due on %(date)s (%(days)s days ago).",
                amount=format_amount(self.env, overdue, currency),
                date=format_date(self.env, oldest),
                days=(today - oldest).days,
            ))

        limit = partner.sudo().with_company(company).credit_limit
        if include_order_amount and limit > 0:
            debt = partner.sudo().with_company(company).credit
            order_amount = self.currency_id._convert(
                self.amount_total, currency, company, today)
            exposure = debt + order_amount
            if currency.compare_amounts(exposure, limit) > 0:
                reasons.append(self.env._(
                    "Credit limit %(limit)s: debt %(debt)s + this order %(order)s = %(total)s.",
                    limit=format_amount(self.env, limit, currency),
                    debt=format_amount(self.env, debt, currency),
                    order=format_amount(self.env, order_amount, currency),
                    total=format_amount(self.env, exposure, currency),
                ))
        return reasons

    @api.depends("partner_id", "amount_total", "state", "bg_credit_release_uid", "picking_ids.state")
    @api.depends_context("lang")
    def _compute_bg_credit_stop(self):
        for order in self:
            reasons = []
            if order.partner_id and order.state in ("draft", "sent"):
                reasons = order._bg_credit_stop_reasons()
            elif order.partner_id and order.state == "sale" and order._bg_has_pending_delivery():
                # a confirmed order is stopped at the delivery, by overdue debt only
                reasons = order._bg_credit_stop_reasons(include_order_amount=False)
            order.bg_credit_stop_reason = "\n".join(reasons) or False
            order.bg_credit_stop = bool(reasons) and not order.bg_credit_release_uid

    def _bg_has_pending_delivery(self):
        self.ensure_one()
        return any(picking.picking_type_code == "outgoing" and picking.state not in ("done", "cancel")
                   for picking in self.picking_ids)

    def _bg_check_credit_stop(self):
        if bg_can_release_credit_stop(self.env):
            return
        blocked = self.filtered("bg_credit_stop")
        if blocked:
            raise UserError(self.env._(
                "Order %(order)s is not confirmed: the customer is on credit stop.\n\n%(reason)s\n\n"
                "The button \"Request Release\" asks a user who can release the stop.",
                order=blocked[0].name, reason=blocked[0].bg_credit_stop_reason,
            ))

    def action_confirm(self):
        self._bg_check_credit_stop()
        return super().action_confirm()

    def action_bg_release_credit_stop(self):
        if not bg_can_release_credit_stop(self.env):
            raise AccessError(self.env._("Only a user allowed to release the credit stop can do this."))
        for order in self:
            reason = order.bg_credit_stop_reason
            order.write({
                "bg_credit_release_uid": self.env.uid,
                "bg_credit_release_date": fields.Datetime.now(),
            })
            order.message_post(body=Markup("<p><b>%s</b></p><p>%s</p>") % (
                self.env._("Credit stop released by %s", self.env.user.name),
                reason or "",
            ))
            # close the release request assigned to this user, if any
            todo = self.env.ref("mail.mail_activity_data_todo")
            order.activity_ids.filtered(
                lambda activity: activity.activity_type_id == todo and activity.user_id == self.env.user
            ).action_feedback(feedback=self.env._("Credit stop released"))
        to_confirm = self.filtered(lambda order: order.state in ("draft", "sent"))
        return to_confirm.action_confirm() if to_confirm else True

    def _bg_credit_stop_releasers(self):
        group = self.env.ref("l10n_bg_distribution.group_credit_stop_release")
        users = group.sudo().all_user_ids.filtered(lambda user: user.active and not user.share)
        users = users.filtered(lambda user: not user._is_superuser())
        company = self.company_id or self.env.company
        users = users.filtered(lambda user: company in user.company_ids) or users
        # the chief accountant rather than the administrator of the database
        return users.filtered(lambda user: not user.has_group("base.group_system")) or users

    def action_bg_request_release(self):
        releasers = self._bg_credit_stop_releasers()
        responsible = releasers[:1] or self.env.ref("base.user_admin")
        todo = self.env.ref("mail.mail_activity_data_todo")
        for order in self:
            # a second click does not stack another identical to-do
            if order.activity_ids.filtered(
                lambda activity: activity.activity_type_id == todo and activity.user_id == responsible
            ):
                continue
            order.activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=responsible.id,
                summary=self.env._("Release the credit stop of %s", order.name),
                note=order.bg_credit_stop_reason,
            )
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "info",
                "message": self.env._("Request sent: %s has an activity to release the credit stop.",
                                      responsible.name),
            },
        }
