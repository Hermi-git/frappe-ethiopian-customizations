import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, flt, get_first_day, get_last_day, getdate

from hrms.payroll.doctype.salary_structure.salary_structure import make_salary_slip

from ethiopian_customizations.payroll.income_tax import ensure_income_tax_slab
from ethiopian_customizations.tests.test_ethiopian_payroll import (
	SALARY_STRUCTURE,
	component,
	ethiopian_fiscal_year,
	make_employee_with_salary,
	make_holiday_list,
	make_payroll_period,
	make_salary_structure,
	quick_method_tax,
)
from ethiopian_customizations.tests.utils import TEST_COMPANY

BONUS = "_Test Ethiopian Performance Bonus"


class TestEthiopianNetSalary(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_income_tax_slab()
		cls.period_start, cls.period_end = ethiopian_fiscal_year(getdate())
		cls.month_start = get_first_day(add_months(cls.period_start, 1))
		make_payroll_period(cls.period_start, cls.period_end)
		make_holiday_list(cls.period_start, cls.period_end)
		make_salary_structure()
		make_bonus_component()

	def make_slip(self, employee):
		slip = make_salary_slip(
			SALARY_STRUCTURE, employee=employee, posting_date=get_last_day(self.month_start)
		)
		slip.start_date = self.month_start
		slip.insert()
		return slip

	def test_net_salary_in_every_bracket(self):
		for base in (1800, 3000, 5500, 8500, 12000, 20000):
			slip = self.make_slip(make_employee_with_salary(base, self.period_start))
			pension = base * 0.07
			tax = quick_method_tax(base)

			self.assertAlmostEqual(
				component(slip, "deductions", "Employee Pension"), pension, 2, f"base {base}"
			)
			self.assertAlmostEqual(
				component(slip, "deductions", "Employment Income Tax"), tax, 2, f"base {base}"
			)
			self.assertAlmostEqual(flt(slip.net_pay), base - pension - tax, 2, f"base {base}")

	def test_one_off_bonus_is_taxed_in_its_month(self):
		employee = make_employee_with_salary(10000, self.period_start)
		make_bonus(employee, 3000, add_days(self.month_start, 14))
		slip = self.make_slip(employee)

		self.assertEqual(component(slip, "earnings", BONUS), 3000)
		self.assertEqual(slip.gross_pay, 13000)
		# Pension stays on the 10,000 basic; tax is 13,000 x 30% - 1,350
		self.assertEqual(component(slip, "deductions", "Employee Pension"), 700)
		self.assertEqual(component(slip, "deductions", "Employment Income Tax"), 2550)
		self.assertEqual(component(slip, "employer_contributions", "Employer Pension"), 1100)
		self.assertEqual(slip.net_pay, 9750)


def make_bonus_component():
	if frappe.db.exists("Salary Component", BONUS):
		return

	frappe.get_doc(
		{
			"doctype": "Salary Component",
			"salary_component": BONUS,
			"salary_component_abbr": "ETPB",
			"type": "Earning",
			"is_tax_applicable": 1,
			"depends_on_payment_days": 0,
		}
	).insert()


def make_bonus(employee, amount, payroll_date):
	bonus = frappe.get_doc(
		{
			"doctype": "Additional Salary",
			"naming_series": "HR-ADS-.YY.-.MM.-",
			"employee": employee,
			"salary_component": BONUS,
			"amount": amount,
			"payroll_date": payroll_date,
			"company": TEST_COMPANY,
			"currency": "ETB",
			"overwrite_salary_structure_amount": 0,
		}
	)
	bonus.insert()
	bonus.submit()
	return bonus
