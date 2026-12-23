import frappe
from frappe.utils import getdate

from erpnext.setup.utils import set_defaults_for_tests

TEST_COMPANY = "Ethio Customizations Test PLC"
TEST_COMPANY_ABBR = "ECT"


def before_tests():
	"""Give tests an Ethiopian company in ETB with ERPNext's standard chart and VAT template."""
	frappe.clear_cache()

	if not frappe.db.exists("Company", TEST_COMPANY):
		if frappe.is_setup_complete():
			create_test_company()
		else:
			run_setup_wizard()

	set_defaults_for_tests()
	frappe.db.commit()  # nosemgrep


def run_setup_wizard():
	from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

	year = getdate().year
	setup_complete(
		{
			"currency": "ETB",
			"full_name": "Test User",
			"company_name": TEST_COMPANY,
			"company_abbr": TEST_COMPANY_ABBR,
			"timezone": "Africa/Addis_Ababa",
			"industry": "Manufacturing",
			"country": "Ethiopia",
			"fy_start_date": f"{year}-01-01",
			"fy_end_date": f"{year}-12-31",
			"language": "english",
			"company_tagline": "Testing",
			"email": "test@example.com",
			"password": "test",
			"chart_of_accounts": "Standard",
		}
	)


def create_test_company():
	frappe.get_doc(
		{
			"doctype": "Company",
			"company_name": TEST_COMPANY,
			"abbr": TEST_COMPANY_ABBR,
			"default_currency": "ETB",
			"country": "Ethiopia",
			"chart_of_accounts": "Standard",
		}
	).insert()
