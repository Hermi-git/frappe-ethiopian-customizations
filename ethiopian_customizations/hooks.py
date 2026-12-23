app_name = "ethiopian_customizations"
app_title = "Ethiopian Customizations"
app_publisher = "Hermela Andargie"
app_description = "Custom Frappe app for Ethiopian tax and payroll regulations on ERPNext"
app_email = "andargiehermela1@gmail.com"
app_license = "MIT"
required_apps = ["frappe", "erpnext", "hrms"]

# Fixtures
# Exports custom fields, salary components, income tax slabs, etc.
# These are auto-created when the app is installed on a new site.
fixtures = [
    {
        "dt": "Custom Field",
        "filters": [["module", "=", "Ethiopian Customizations"]],
    },
]

# Document Events
# Hooks into existing DocTypes without modifying core ERPNext code.
doc_events = {}

# Scheduled Tasks
scheduler_events = {}

# App includes (CSS/JS loaded in the web app)
# app_include_css = "/assets/ethiopian_customizations/css/ethiopian_customizations.css"
# app_include_js = "/assets/ethiopian_customizations/js/ethiopian_customizations.js"
