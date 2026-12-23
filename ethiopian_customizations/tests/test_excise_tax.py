import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt, today
from frappe.utils.nestedset import get_root_of

from erpnext.accounts.doctype.sales_invoice.sales_invoice import make_sales_return

from ethiopian_customizations.excise_tax.calculator import apply_excise, get_excise_account
from ethiopian_customizations.tests.utils import TEST_COMPANY

EXCISE_ITEM = "_Test Excise Item"
PLAIN_ITEM = "_Test Non Excise Item"
CUSTOMER = "_Test Excise Customer"


class TestExciseTax(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.excise_account = get_excise_account(TEST_COMPANY)
		cls.vat_account = get_vat_account(TEST_COMPANY)
		make_item(EXCISE_ITEM, excise_rate=10)
		make_item(PLAIN_ITEM, excise_rate=0)
		make_customer(CUSTOMER)

	def make_invoice(self, items, taxes=None, submit=False):
		si = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"company": TEST_COMPANY,
				"customer": CUSTOMER,
				"posting_date": today(),
				"due_date": today(),
				"items": [{"item_code": code, "qty": qty, "rate": rate} for code, qty, rate in items],
				"taxes": self.vat_rows() if taxes is None else taxes,
			}
		)
		si.insert()
		if submit:
			si.submit()
		return si

	def vat_rows(self):
		return [
			{
				"charge_type": "On Net Total",
				"account_head": self.vat_account,
				"description": "VAT 15%",
				"rate": 15,
			}
		]

	def test_formula(self):
		self.assertEqual(apply_excise(100, 10), 110)
		self.assertEqual(apply_excise(250, 0), 250)
		self.assertEqual(apply_excise(80, 100), 160)

	def test_company_gets_default_excise_account(self):
		self.assertTrue(self.excise_account)
		account = frappe.get_doc("Account", self.excise_account)
		self.assertEqual(account.account_type, "Tax")
		self.assertEqual(
			frappe.db.get_value("Account", account.parent_account, "account_name"), "Duties and Taxes"
		)

	def test_excise_is_added_to_item_rate(self):
		item = self.make_invoice([(EXCISE_ITEM, 2, 100)]).items[0]

		self.assertEqual(item.custom_excise_rate, 10)
		self.assertEqual(item.custom_base_rate, 100)
		self.assertEqual(item.rate, 110)
		self.assertEqual(item.amount, 220)
		# The excise row is included in the rate, so the net rate excludes it again
		self.assertEqual(item.net_rate, 100)
		self.assertEqual(item.net_amount, 200)

	def test_excise_row_and_vat_on_excise_inclusive_amount(self):
		si = self.make_invoice([(EXCISE_ITEM, 2, 100)])
		excise, vat = si.taxes

		self.assertEqual(excise.account_head, self.excise_account)
		self.assertEqual(excise.included_in_print_rate, 1)
		self.assertEqual(excise.tax_amount, 20)

		self.assertEqual(vat.account_head, self.vat_account)
		self.assertEqual(vat.charge_type, "On Previous Row Total")
		self.assertEqual(str(vat.row_id), "1")
		self.assertEqual(vat.tax_amount, 33)

		self.assertEqual(si.net_total, 200)
		self.assertEqual(si.total_taxes_and_charges, 53)
		self.assertEqual(si.grand_total, 253)

	def test_saving_again_does_not_reapply_excise(self):
		si = self.make_invoice([(EXCISE_ITEM, 2, 100)])
		si.save()
		si.reload()
		si.save()

		self.assertEqual(si.items[0].rate, 110)
		self.assertEqual(len(si.taxes), 2)
		self.assertEqual(si.grand_total, 253)

	def test_items_without_excise_are_unchanged(self):
		si = self.make_invoice([(PLAIN_ITEM, 1, 50)])

		self.assertEqual(si.items[0].rate, 50)
		self.assertEqual(len(si.taxes), 1)
		self.assertEqual(si.taxes[0].charge_type, "On Net Total")
		self.assertEqual(si.taxes[0].tax_amount, 7.5)
		self.assertEqual(si.grand_total, 57.5)

	def test_mixed_invoice_charges_excise_only_on_excise_items(self):
		si = self.make_invoice([(EXCISE_ITEM, 1, 100), (PLAIN_ITEM, 1, 50)])
		excise, vat = si.taxes

		self.assertEqual([row.rate for row in si.items], [110, 50])
		self.assertEqual(excise.tax_amount, 10)
		self.assertEqual(vat.tax_amount, 24)
		self.assertEqual(si.grand_total, 184)

	def test_edited_rate_gets_fresh_excise(self):
		si = self.make_invoice([(EXCISE_ITEM, 1, 100)])
		si.items[0].rate = 200
		si.save()

		self.assertEqual(si.items[0].custom_base_rate, 200)
		self.assertEqual(si.items[0].rate, 220)
		self.assertEqual(si.taxes[0].tax_amount, 20)

	def test_submit_posts_excise_and_vat_to_ledger(self):
		si = self.make_invoice([(EXCISE_ITEM, 2, 100)], submit=True)

		self.assertEqual(self.gl_credit(si.name, self.excise_account), 20)
		self.assertEqual(self.gl_credit(si.name, self.vat_account), 33)

	def test_return_keeps_excise_rate_of_original_invoice(self):
		si = self.make_invoice([(EXCISE_ITEM, 2, 100)], submit=True)
		frappe.db.set_value("Item", EXCISE_ITEM, "custom_excise_rate", 20)
		try:
			credit_note = make_sales_return(si.name)
			credit_note.insert()
		finally:
			frappe.db.set_value("Item", EXCISE_ITEM, "custom_excise_rate", 10)

		self.assertEqual(credit_note.items[0].custom_excise_rate, 10)
		self.assertEqual(credit_note.items[0].rate, 110)
		self.assertEqual(credit_note.taxes[0].tax_amount, -20)
		self.assertEqual(credit_note.grand_total, -253)

	def test_ethiopia_vat_template(self):
		template = frappe.db.get_value(
			"Sales Taxes and Charges Template", {"company": TEST_COMPANY, "title": "Ethiopia Tax"}
		)
		if not template:
			self.skipTest("ERPNext did not create the Ethiopia Tax template")

		rows = [
			{field: row.get(field) for field in ("charge_type", "account_head", "description", "rate")}
			for row in frappe.get_doc("Sales Taxes and Charges Template", template).taxes
		]
		si = self.make_invoice([(EXCISE_ITEM, 2, 100)], taxes=rows)

		self.assertEqual(si.taxes[0].tax_amount, 20)
		self.assertEqual(si.taxes[1].tax_amount, 33)
		self.assertEqual(si.grand_total, 253)

	def test_missing_excise_account_is_reported(self):
		frappe.db.set_value("Company", TEST_COMPANY, "custom_excise_tax_account", None)
		try:
			with self.assertRaises(frappe.ValidationError):
				self.make_invoice([(EXCISE_ITEM, 1, 100)])
		finally:
			frappe.db.set_value("Company", TEST_COMPANY, "custom_excise_tax_account", self.excise_account)

	def test_negative_excise_rate_is_rejected(self):
		item = frappe.get_doc("Item", PLAIN_ITEM)
		item.custom_excise_rate = -5
		with self.assertRaises(frappe.ValidationError):
			item.save()

	def gl_credit(self, voucher_no, account):
		return flt(
			frappe.db.get_value(
				"GL Entry",
				{"voucher_no": voucher_no, "account": account, "is_cancelled": 0},
				"credit",
			)
		)


def get_vat_account(company):
	account = frappe.db.get_value("Account", {"company": company, "account_name": "VAT", "is_group": 0})
	if account:
		return account

	parent = frappe.db.get_value(
		"Account", {"company": company, "account_name": "Duties and Taxes", "is_group": 1}
	)
	return (
		frappe.get_doc(
			{
				"doctype": "Account",
				"account_name": "VAT",
				"parent_account": parent,
				"company": company,
				"account_type": "Tax",
				"tax_rate": 15,
			}
		)
		.insert()
		.name
	)


def make_item(item_code, excise_rate):
	if frappe.db.exists("Item", item_code):
		frappe.db.set_value("Item", item_code, "custom_excise_rate", excise_rate)
		return

	frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": item_code,
			"item_name": item_code,
			"item_group": make_leaf("Item Group", "_Test Excise Item Group"),
			"stock_uom": "Nos",
			"is_stock_item": 0,
			"custom_hsn": "2203.00",
			"custom_excise_rate": excise_rate,
		}
	).insert()


def make_customer(customer_name):
	if frappe.db.exists("Customer", customer_name):
		return

	frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": customer_name,
			"customer_group": make_leaf("Customer Group", "_Test Excise Customer Group"),
			"territory": make_leaf("Territory", "_Test Excise Territory"),
		}
	).insert()


def make_leaf(doctype, name):
	"""ERPNext rejects group nodes on masters, so create a leaf under the tree root."""
	if not frappe.db.exists(doctype, name):
		parent_field = "parent_" + frappe.scrub(doctype)
		frappe.get_doc(
			{
				"doctype": doctype,
				frappe.scrub(doctype) + "_name": name,
				parent_field: get_root_of(doctype),
				"is_group": 0,
			}
		).insert()
	return name
