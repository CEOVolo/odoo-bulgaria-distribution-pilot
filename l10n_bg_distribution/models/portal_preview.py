"""The "Preview" button of a quotation or an invoice opens the portal page in the customer's language.

The standard link is /my/orders/<id>?access_token=... without a language
prefix, so the page follows the browser and cookies of the employee who
clicks it. For an outgoing document the employee wants to see what the
customer sees, so the URL gets the prefix of the partner's language (/bg/my/...).
"""
from odoo import models


def bg_prefix_partner_lang(env, action, partner):
    url = action.get("url") if isinstance(action, dict) else None
    if not url or not url.startswith("/my/") or not partner.lang:
        return action
    lang = env["res.lang"]._get_data(code=partner.lang)
    if lang and lang.url_code:
        action["url"] = "/%s%s" % (lang.url_code, url)
    return action


class SaleOrder(models.Model):
    _inherit = "sale.order"

    def action_preview_sale_order(self):
        return bg_prefix_partner_lang(self.env, super().action_preview_sale_order(), self.partner_id)


class AccountMove(models.Model):
    _inherit = "account.move"

    def preview_invoice(self):
        return bg_prefix_partner_lang(self.env, super().preview_invoice(), self.partner_id)
