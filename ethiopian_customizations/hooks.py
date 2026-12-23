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
]

doc_events = {}
