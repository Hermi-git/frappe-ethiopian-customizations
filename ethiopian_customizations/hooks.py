app_name = "ethiopian_customizations"
app_title = "Ethiopian Customizations"
app_publisher = "Hermela Andargie"
app_description = "Custom Frappe app for Ethiopian tax and payroll regulations on ERPNext"
app_email = "andargiehermela1@gmail.com"
app_license = "MIT"
required_apps = ["frappe/erpnext", "frappe/hrms"]

# Exported records that are synced into every site on install and migrate
fixtures = [
	{
		"dt": "Custom Field",
		"filters": [["module", "=", "Ethiopian Customizations"]],
	},
	{
		"dt": "Salary Component",
		"filters": [
			["name", "in", ["Basic Salary", "Employee Pension", "Employer Pension", "Employment Income Tax"]]
		],
	},
]

# after_install runs before fixtures are synced, so setup that needs custom fields waits for these
after_sync = [
	"ethiopian_customizations.excise_tax.setup.setup_excise_accounts",
	"ethiopian_customizations.payroll.income_tax.ensure_income_tax_slab",
]
after_migrate = [
	"ethiopian_customizations.excise_tax.setup.setup_excise_accounts",
	"ethiopian_customizations.payroll.income_tax.ensure_income_tax_slab",
]

before_tests = "ethiopian_customizations.tests.utils.before_tests"

override_doctype_class = {
	"Sales Invoice": "ethiopian_customizations.overrides.sales_invoice.ExciseSalesInvoice",
	"Salary Slip": "ethiopian_customizations.overrides.salary_slip.EthiopianSalarySlip",
}

doc_events = {
	"Item": {
		"validate": "ethiopian_customizations.excise_tax.setup.validate_item_excise_rate",
	},
	"Company": {
		"on_update": "ethiopian_customizations.excise_tax.setup.on_company_update",
	},
}
