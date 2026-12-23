import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, add_years, flt, get_first_day, get_last_day, getdate

from hrms.payroll.doctype.income_tax_slab.income_tax_slab import calculate_tax_by_tax_slab
from hrms.payroll.doctype.salary_structure.salary_structure import make_salary_slip

from ethiopian_customizations.payroll.income_tax import (
	EFFECTIVE_FROM,
	INCOME_TAX_SLAB,
	MONTHLY_BRACKETS,
	ensure_income_tax_slab,
)
from ethiopian_customizations.tests.utils import TEST_COMPANY

SALARY_STRUCTURE = "_Test Ethiopian Regular Employee"
HOLIDAY_LIST = "_Test Ethiopian Payroll Holidays"

# Quick-calculation table published with Proclamation No. 1395/2025: tax = income x rate - deduction
QUICK_DEDUCTIONS = ((2000, 0, 0), (4000, 15, 300), (7000, 20, 500), (10000, 25, 850), (14000, 30, 1350))
TOP_RATE, TOP_DEDUCTION = 35, 2050


def quick_method_tax(income):
	for upper, rate, deduction in QUICK_DEDUCTIONS:
		if income <= upper:
			return income * rate / 100 - deduction
	return income * TOP_RATE / 100 - TOP_DEDUCTION


def ethiopian_fiscal_year(date):
	"""Ethiopian fiscal year runs Hamle 1 to Sene 30, i.e. 8 July to 7 July."""
	date = getdate(date)
	start = getdate(f"{date.year}-07-08")
	if date < start:
		start = getdate(f"{date.year - 1}-07-08")
	return start, add_days(add_years(start, 1), -1)


class TestEthiopianPayroll(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_income_tax_slab()
		cls.period_start, cls.period_end = ethiopian_fiscal_year(getdate())
		make_payroll_period(cls.period_start, cls.period_end)
		make_holiday_list(cls.period_start, cls.period_end)
		make_salary_structure()

	def make_slip(self, base, month_offset=1, employee=None):
		employee = employee or make_employee_with_salary(base, self.period_start)
		month_start = get_first_day(add_months(self.period_start, month_offset))
		slip = make_salary_slip(SALARY_STRUCTURE, employee=employee, posting_date=get_last_day(month_start))
		slip.start_date = month_start
		slip.insert()
		return slip

	def test_slab_matches_proclamation(self):
		slab = frappe.get_doc("Income Tax Slab", INCOME_TAX_SLAB)

		self.assertEqual(slab.docstatus, 1)
		self.assertEqual(slab.currency, "ETB")
		self.assertEqual(slab.custom_is_monthly_slab, 1)
		self.assertEqual(str(slab.effective_from), EFFECTIVE_FROM)
		self.assertEqual(
			[(flt(s.from_amount), flt(s.to_amount), flt(s.percent_deduction)) for s in slab.slabs],
			[tuple(map(float, row)) for row in MONTHLY_BRACKETS],
		)

	def test_brackets_match_quick_deduction_method(self):
		slab = frappe.get_doc("Income Tax Slab", INCOME_TAX_SLAB)
		for income in (0, 1500, 2000, 3000, 4000, 5500, 7000, 8500, 10000, 12000, 14000, 20000, 50000):
			tax, __ = calculate_tax_by_tax_slab(income, slab)
			self.assertAlmostEqual(tax, quick_method_tax(income), places=2, msg=f"income {income}")

	def test_salary_slip_for_regular_employee(self):
		slip = self.make_slip(10000)

		self.assertEqual(slip.payment_days, slip.total_working_days)
		self.assertEqual(component(slip, "earnings", "Basic Salary"), 10000)
		self.assertEqual(component(slip, "deductions", "Employee Pension"), 700)
		# 10,000 x 25% - 850: pension is not deducted before tax
		self.assertEqual(component(slip, "deductions", "Employment Income Tax"), 1650)
		self.assertEqual(component(slip, "employer_contributions", "Employer Pension"), 1100)
		self.assertEqual(slip.gross_pay, 10000)
		self.assertEqual(slip.total_deduction, 2350)
		self.assertEqual(slip.net_pay, 7650)

	def test_salary_slip_in_top_bracket(self):
		slip = self.make_slip(20000)

		self.assertEqual(component(slip, "deductions", "Employment Income Tax"), 4950)
		self.assertEqual(component(slip, "deductions", "Employee Pension"), 1400)
		self.assertEqual(component(slip, "employer_contributions", "Employer Pension"), 2200)
		self.assertEqual(slip.net_pay, 13650)

	def test_salary_below_tax_free_threshold(self):
		slip = self.make_slip(1800)

		self.assertEqual(component(slip, "deductions", "Employment Income Tax"), 0)
		self.assertEqual(component(slip, "deductions", "Employee Pension"), 126)
		self.assertEqual(slip.net_pay, 1674)

	def test_employer_pension_is_not_deducted_from_pay(self):
		slip = self.make_slip(10000)

		self.assertNotIn("Employer Pension", [d.salary_component for d in slip.deductions])
		self.assertEqual(slip.net_pay, slip.gross_pay - slip.total_deduction)

	def test_tax_is_the_same_in_any_month_of_the_year(self):
		employee = make_employee_with_salary(10000, self.period_start)
		early = self.make_slip(10000, month_offset=1, employee=employee)
		late = self.make_slip(10000, month_offset=10, employee=employee)

		self.assertEqual(component(early, "deductions", "Employment Income Tax"), 1650)
		self.assertEqual(component(late, "deductions", "Employment Income Tax"), 1650)

	def test_issue_example_of_8000_etb(self):
		slip = self.make_slip(8000)

		# 8,000 x 25% - 850
		self.assertEqual(component(slip, "deductions", "Employment Income Tax"), 1150)

	def test_late_starter_is_taxed_on_the_month_alone(self):
		# Paid only for the last three months of the year: HRMS's annual projection would tax
		# 30,000 as one income and charge far more than the monthly slab allows
		late_start = get_first_day(add_months(self.period_start, 10))
		employee = make_employee_with_salary(10000, late_start)
		slip = self.make_slip(10000, month_offset=10, employee=employee)

		self.assertEqual(component(slip, "deductions", "Employment Income Tax"), 1650)
		self.assertEqual(slip.net_pay, 7650)


def component(slip, table, salary_component):
	return next(
		(flt(row.amount) for row in slip.get(table) if row.salary_component == salary_component),
		0.0,
	)


def make_payroll_period(start, end):
	ensure_fiscal_year_covers(end)
	name = f"_Test Ethiopian FY {start.year}"
	if not frappe.db.exists("Payroll Period", name):
		frappe.get_doc(
			{
				"doctype": "Payroll Period",
				"__newname": name,
				"company": TEST_COMPANY,
				"start_date": start,
				"end_date": end,
			}
		).insert()


def ensure_fiscal_year_covers(date):
	"""ERPNext posts nothing outside a fiscal year, and a new site may only have the current one."""
	frappe.cache.delete_value("fiscal_years")
	covered = {"year_start_date": ("<=", date), "year_end_date": (">=", date), "disabled": 0}
	# Add the following year until the date is covered; a few years at most
	for __ in range(3):
		if frappe.db.exists("Fiscal Year", covered):
			return

		last_end = frappe.db.get_value(
			"Fiscal Year", {"disabled": 0}, "year_end_date", order_by="year_end_date desc"
		)
		start = add_days(last_end, 1)
		end = add_days(add_years(start, 1), -1)
		frappe.get_doc(
			{
				"doctype": "Fiscal Year",
				"year": f"_Test {start} to {end}",
				"year_start_date": start,
				"year_end_date": end,
			}
		).insert()

	if not frappe.db.exists("Fiscal Year", covered):
		frappe.throw(f"No fiscal year could be created to cover {date}")


def make_holiday_list(start, end):
	if not frappe.db.exists("Holiday List", HOLIDAY_LIST):
		frappe.get_doc(
			{
				"doctype": "Holiday List",
				"holiday_list_name": HOLIDAY_LIST,
				"from_date": start,
				"to_date": end,
			}
		).insert()
	frappe.db.set_value("Company", TEST_COMPANY, "default_holiday_list", HOLIDAY_LIST)
	assign_holiday_list_to_company(start)


def assign_holiday_list_to_company(from_date):
	# Built here rather than imported from HRMS's tests: importing those runs ERPNext's whole test
	# bootstrap, which needs built assets and an Indian test company
	filters = {"applicable_for": "Company", "assigned_to": TEST_COMPANY, "holiday_list": HOLIDAY_LIST}
	if frappe.db.exists("Holiday List Assignment", filters):
		return

	assignment = frappe.get_doc(
		{
			"doctype": "Holiday List Assignment",
			**filters,
			"employee_company": TEST_COMPANY,
			"from_date": from_date,
		}
	)
	assignment.insert()
	assignment.submit()


def make_salary_structure(name=SALARY_STRUCTURE, extra_earnings=()):
	if frappe.db.exists("Salary Structure", name):
		return

	structure = frappe.get_doc(
		{
			"doctype": "Salary Structure",
			"__newname": name,
			"company": TEST_COMPANY,
			"currency": "ETB",
			"payroll_frequency": "Monthly",
			"is_active": "Yes",
			"earnings": [
				{
					"salary_component": "Basic Salary",
					"abbr": "BS",
					"amount_based_on_formula": 1,
					"formula": "base",
					"depends_on_payment_days": 1,
					"is_tax_applicable": 1,
				},
				*extra_earnings,
			],
			"deductions": [
				{
					"salary_component": "Employee Pension",
					"abbr": "EPEN",
					"amount_based_on_formula": 1,
					"formula": "BS * 0.07",
					# BS is already prorated by payment days
					"depends_on_payment_days": 0,
				},
				{
					"salary_component": "Employment Income Tax",
					"abbr": "EIT",
					"variable_based_on_taxable_salary": 1,
				},
			],
			"employer_contributions": [
				{
					"salary_component": "Employer Pension",
					"abbr": "ERPEN",
					"amount_based_on_formula": 1,
					"formula": "BS * 0.11",
					# BS is already prorated by payment days
					"depends_on_payment_days": 0,
				}
			],
		}
	)
	structure.insert()
	structure.submit()


def make_employee_with_salary(base, from_date, salary_structure=SALARY_STRUCTURE):
	employee = frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": "Test",
			"last_name": f"Employee {frappe.generate_hash(length=6)}",
			"company": TEST_COMPANY,
			"gender": "Female",
			"date_of_birth": "1990-01-01",
			"date_of_joining": "2020-01-01",
			"status": "Active",
		}
	).insert()

	assignment = frappe.get_doc(
		{
			"doctype": "Salary Structure Assignment",
			"employee": employee.name,
			"salary_structure": salary_structure,
			"company": TEST_COMPANY,
			"currency": "ETB",
			"from_date": from_date,
			"base": base,
			"income_tax_slab": INCOME_TAX_SLAB,
		}
	)
	assignment.insert()
	assignment.submit()
	return employee.name
