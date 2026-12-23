from hrms.payroll.doctype.salary_slip.salary_slip import SalarySlip

from ethiopian_customizations.payroll.income_tax import calculate_monthly_tax


class EthiopianSalarySlip(SalarySlip):
	def calculate_variable_tax(self, tax_component, has_additional_salary_tax_component=False):
		if has_additional_salary_tax_component or not self.tax_slab.get("custom_is_monthly_slab"):
			return super().calculate_variable_tax(tax_component, has_additional_salary_tax_component)

		calculate_monthly_tax(self, tax_component)
