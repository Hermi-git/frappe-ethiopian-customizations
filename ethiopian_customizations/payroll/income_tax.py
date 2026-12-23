import frappe
from frappe.utils import flt

from hrms.payroll.doctype.income_tax_slab.income_tax_slab import calculate_tax_by_tax_slab

INCOME_TAX_SLAB = "Ethiopia Employment Income Tax 2025"

# Income Tax (Amendment) Proclamation No. 1395/2025, in force from 8 July 2025 (Hamle 1, 2017 E.C.)
EFFECTIVE_FROM = "2025-07-08"

# Monthly employment income in ETB: (from, to, rate %); a "to" of 0 means no upper limit
MONTHLY_BRACKETS = (
	(0, 2000, 0),
	(2000, 4000, 15),
	(4000, 7000, 20),
	(7000, 10000, 25),
	(10000, 14000, 30),
	(14000, 0, 35),
)


def ensure_income_tax_slab():
	if frappe.db.exists("Income Tax Slab", INCOME_TAX_SLAB):
		return

	slab = frappe.get_doc(
		{
			"doctype": "Income Tax Slab",
			"__newname": INCOME_TAX_SLAB,
			"effective_from": EFFECTIVE_FROM,
			"currency": "ETB",
			"allow_tax_exemption": 1,
			"custom_is_monthly_slab": 1,
			"slabs": [
				{"from_amount": start, "to_amount": end, "percent_deduction": rate}
				for start, end, rate in MONTHLY_BRACKETS
			],
		}
	)
	slab.insert(ignore_permissions=True)
	slab.submit()


def calculate_monthly_tax(slip, tax_component):
	"""Tax this slip's own taxable pay on the monthly slab, without projecting the year."""
	taxable_earnings = flt(slip.current_structured_taxable_earnings) + flt(slip.current_additional_earnings)

	eval_locals, __ = slip.get_data_for_eval()
	tax_amount, __ = calculate_tax_by_tax_slab(
		taxable_earnings, slip.tax_slab, slip.whitelisted_globals, eval_locals
	)
	tax_amount = max(0.0, flt(tax_amount))

	previous_tax = slip.get_tax_paid_in_period(slip.payroll_period.start_date, slip.start_date, tax_component)
	remaining_months = max(round(flt(slip.remaining_sub_periods)), 1)

	slip.previous_total_paid_taxes = previous_tax
	# Feeds the slip's income tax breakup: tax so far plus this month's tax for the rest of the period
	slip.total_structured_tax_amount = previous_tax + tax_amount * remaining_months
	slip.current_structured_tax_amount = tax_amount
	slip.full_tax_on_additional_earnings = 0.0
	slip.current_tax_amount = tax_amount
	slip.current_tax_amount_for_payment_days = tax_amount

	slip._component_based_variable_tax[tax_component].update(
		{
			"previous_total_paid_taxes": previous_tax,
			"total_structured_tax_amount": slip.total_structured_tax_amount,
			"current_structured_tax_amount": tax_amount,
			"full_tax_on_additional_earnings": 0.0,
			"current_tax_amount": tax_amount,
			"current_tax_amount_for_payment_days": tax_amount,
		}
	)
