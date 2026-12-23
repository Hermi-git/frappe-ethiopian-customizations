import json
from functools import cached_property

import frappe
from frappe import _
from frappe.utils import cint, flt

from erpnext.controllers.taxes_and_totals import calculate_taxes_and_totals

PREVIOUS_ROW_CHARGE_TYPES = ("On Previous Row Amount", "On Previous Row Total")


def apply_excise(rate: float, excise_rate: float) -> float:
	"""New Rate = Old Rate + (Old Rate x Excise Rate)."""
	return flt(rate) + flt(rate) * flt(excise_rate) / 100


def get_excise_account(company: str) -> str | None:
	return frappe.get_cached_value("Company", company, "custom_excise_tax_account")


class ExciseTaxesAndTotals(calculate_taxes_and_totals):
	"""ERPNext's tax engine with item-wise excise applied to Sales Invoice rates.

	Each item's rate is grossed up by its excise rate, and an Excise Tax row that is
	included in the rate carries the excise amount, so totals are not double counted.
	"""

	def calculate_item_values(self):
		applies = not (self.doc.flags.is_consolidated or self.discount_amount_applied)
		if applies:
			self.restore_rates_before_excise()

		super().calculate_item_values()

		if applies:
			self.apply_excise_to_rates()

	def initialize_taxes(self):
		if not self.doc.get("is_consolidated"):
			self.sync_excise_tax_row()
		super().initialize_taxes()

	def restore_rates_before_excise(self):
		# An unchanged rate already carries excise from the previous calculation
		for item in self.doc.items:
			if item.custom_rate_with_excise and flt(item.rate, item.precision("rate")) == flt(
				item.custom_rate_with_excise, item.precision("rate")
			):
				item.rate = item.custom_base_rate

	def apply_excise_to_rates(self):
		for item in self.doc.items:
			excise_rate = self.get_item_excise_rate(item)
			item.custom_excise_rate = excise_rate
			item.custom_base_rate = item.rate

			if excise_rate:
				item.rate = flt(apply_excise(item.rate, excise_rate), item.precision("rate"))
				item.net_rate = item.rate
				item.amount = flt(self.get_item_amount(item), item.precision("amount"))
				item.net_amount = item.amount
				self._set_in_company_currency(item, ["rate", "net_rate", "amount", "net_amount"])

			item.custom_rate_with_excise = item.rate

	def get_item_excise_rate(self, item) -> float:
		# Returns keep the excise rate of the invoice they reverse
		if self.doc.get("is_return") and self.doc.get("return_against"):
			return flt(item.custom_excise_rate)
		if not item.item_code:
			return 0.0
		return flt(frappe.get_cached_value("Item", item.item_code, "custom_excise_rate"))

	def get_item_amount(self, item) -> float:
		qty = self.get_billed_qty(item)
		if not qty and self.doc.get("is_return"):
			return -flt(item.rate)
		if not qty and self.doc.get("is_debit_note"):
			return flt(item.rate)
		return flt(item.rate) * qty

	@cached_property
	def excise_account(self) -> str | None:
		return get_excise_account(self.doc.company)

	def sync_excise_tax_row(self):
		needs_excise = any(flt(item.custom_excise_rate) for item in self.doc.items)
		if needs_excise and not self.excise_account:
			frappe.throw(
				_(
					"Set the Default Excise Tax Account on Company {0} to invoice items that have an excise rate."
				).format(frappe.bold(self.doc.company)),
				title=_("Excise Tax Account Missing"),
			)

		row = self.find_excise_row()
		if not row:
			if not needs_excise:
				return
			row = self.doc.append("taxes", {"account_head": self.excise_account})

		row.update(
			{
				"charge_type": "On Net Total",
				"row_id": None,
				"rate": 0,
				"included_in_print_rate": 1,
				"description": row.description or _("Excise Tax"),
				"cost_center": row.cost_center
				or self.doc.get("cost_center")
				or frappe.get_cached_value("Company", self.doc.company, "cost_center"),
			}
		)
		self.move_to_top(row)
		self.charge_net_total_taxes_on_excise_inclusive_amount()

		for item in self.doc.items:
			item_tax_map = json.loads(item.item_tax_rate or "{}")
			item_tax_map[self.excise_account] = flt(item.custom_excise_rate)
			item.item_tax_rate = json.dumps(item_tax_map)

	def find_excise_row(self):
		if not self.excise_account:
			return None
		return next((tax for tax in self.doc.get("taxes") if tax.account_head == self.excise_account), None)

	def move_to_top(self, row):
		taxes = self.doc.get("taxes")
		if taxes[0] is row:
			return

		old_positions = {id(tax): position for position, tax in enumerate(taxes, start=1)}
		taxes.remove(row)
		taxes.insert(0, row)
		new_position = {old_positions[id(tax)]: position for position, tax in enumerate(taxes, start=1)}

		for position, tax in enumerate(taxes, start=1):
			tax.idx = position
			if tax.charge_type in PREVIOUS_ROW_CHARGE_TYPES and cint(tax.row_id):
				tax.row_id = str(new_position.get(cint(tax.row_id), tax.row_id))

	def charge_net_total_taxes_on_excise_inclusive_amount(self):
		# Row 1 is the excise row, so its running total is the excise-inclusive net amount
		for tax in self.doc.get("taxes")[1:]:
			if tax.charge_type == "On Net Total":
				tax.charge_type = "On Previous Row Total"
				tax.row_id = "1"
