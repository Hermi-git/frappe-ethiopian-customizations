import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_months, get_first_day, get_last_day, getdate

from hrms.payroll.doctype.salary_structure.salary_structure import make_salary_slip

from ethiopian_customizations.payroll.income_tax import ensure_income_tax_slab
from ethiopian_customizations.tests.test_ethiopian_payroll import (
	component,
	ethiopian_fiscal_year,
	make_employee_with_salary,
	make_holiday_list,
	make_payroll_period,
	make_salary_structure,
)

STRUCTURE_WITH_ALLOWANCE = "_Test Ethiopian Employee With Allowance"
ALLOWANCE = "_Test Ethiopian Transport Allowance"


class TestEthiopianPension(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_income_tax_slab()
		cls.period_start, cls.period_end = ethiopian_fiscal_year(getdate())
		make_payroll_period(cls.period_start, cls.period_end)
		make_holiday_list(cls.period_start, cls.period_end)
		make_allowance_component()
		make_salary_structure(
			STRUCTURE_WITH_ALLOWANCE,
			extra_earnings=[
				{
					"salary_component": ALLOWANCE,
					"abbr": "ETTA",
					"amount": 2000,
					"depends_on_payment_days": 0,
					"is_tax_applicable": 1,
				}
			],
		)

	def make_slip(self, base):
		employee = make_employee_with_salary(base, self.period_start, STRUCTURE_WITH_ALLOWANCE)
		month_start = get_first_day(add_months(self.period_start, 1))
		slip = make_salary_slip(
			STRUCTURE_WITH_ALLOWANCE, employee=employee, posting_date=get_last_day(month_start)
		)
		slip.start_date = month_start
		slip.insert()
		return slip

	def test_pensions_are_on_basic_salary_only(self):
		slip = self.make_slip(10000)

		self.assertEqual(component(slip, "earnings", ALLOWANCE), 2000)
		self.assertEqual(slip.gross_pay, 12000)
		# 7% and 11% of the 10,000 basic, not of the 12,000 gross
		self.assertEqual(component(slip, "deductions", "Employee Pension"), 700)
		self.assertEqual(component(slip, "employer_contributions", "Employer Pension"), 1100)

	def test_allowance_is_taxed_but_not_pensioned(self):
		slip = self.make_slip(10000)

		# 12,000 x 30% - 1,350
		self.assertEqual(component(slip, "deductions", "Employment Income Tax"), 2250)
		self.assertEqual(slip.total_deduction, 2950)
		self.assertEqual(slip.net_pay, 9050)


def make_allowance_component():
	if frappe.db.exists("Salary Component", ALLOWANCE):
		return

	frappe.get_doc(
		{
			"doctype": "Salary Component",
			"salary_component": ALLOWANCE,
			"salary_component_abbr": "ETTA",
			"type": "Earning",
			"is_tax_applicable": 1,
			"depends_on_payment_days": 0,
		}
	).insert()
