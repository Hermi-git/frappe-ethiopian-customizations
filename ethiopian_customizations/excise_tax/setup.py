import frappe
from frappe import _
from frappe.utils import flt

EXCISE_ACCOUNT_NAME = "Excise Tax"
TAX_GROUP_ACCOUNT_NAME = "Duties and Taxes"


def ensure_excise_account(company: str) -> str | None:
	"""Create an Excise Tax account under Duties and Taxes and make it the company default."""
	account = frappe.get_cached_value("Company", company, "custom_excise_tax_account")
	if account:
		return account

	account = frappe.db.get_value(
		"Account", {"company": company, "account_name": EXCISE_ACCOUNT_NAME, "is_group": 0}
	)
	if not account:
		parent = frappe.db.get_value(
			"Account", {"company": company, "account_name": TAX_GROUP_ACCOUNT_NAME, "is_group": 1}
		)
		if not parent:
			return None

		account = (
			frappe.get_doc(
				{
					"doctype": "Account",
					"account_name": EXCISE_ACCOUNT_NAME,
					"parent_account": parent,
					"company": company,
					"account_type": "Tax",
					"is_group": 0,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	frappe.db.set_value("Company", company, "custom_excise_tax_account", account)
	return account


def on_company_update(doc, method=None):
	ensure_excise_account(doc.name)


def setup_excise_accounts():
	for company in frappe.get_all("Company", pluck="name"):
		ensure_excise_account(company)


def validate_item_excise_rate(doc, method=None):
	if flt(doc.get("custom_excise_rate")) < 0:
		frappe.throw(_("Excise Rate cannot be negative."), title=_("Invalid Excise Rate"))
