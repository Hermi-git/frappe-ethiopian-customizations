from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice

from ethiopian_customizations.excise_tax.calculator import ExciseTaxesAndTotals


class ExciseSalesInvoice(SalesInvoice):
	def calculate_taxes_and_totals(self):
		ExciseTaxesAndTotals(self)
		self.calculate_commission()
		self.calculate_contribution()
