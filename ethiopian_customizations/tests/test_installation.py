import frappe
from frappe.tests import IntegrationTestCase


class TestInstallation(IntegrationTestCase):
	def test_app_is_installed(self):
		self.assertIn("ethiopian_customizations", frappe.get_installed_apps())

	def test_required_apps_are_installed(self):
		installed = frappe.get_installed_apps()
		for app in ("erpnext", "hrms"):
			self.assertIn(app, installed)

	def test_module_is_registered(self):
		self.assertEqual(
			frappe.db.get_value("Module Def", "Ethiopian Customizations", "app_name"),
			"ethiopian_customizations",
		)
