# Ethiopian Customizations for ERPNext

A custom Frappe application that extends ERPNext and Frappe HR with Ethiopian tax and payroll regulations.

## Features

### Excise Tax on Sales Invoice
- Custom fields (`custom_hsn`, `custom_excise_rate`) on the Item DocType, in its **Tax** tab
- Automatic excise tax calculation: `New Rate = Old Rate + (Old Rate x Excise Rate)`
- Excise tax integration into the Sales Invoice tax table alongside VAT 15%

How it works:

1. On install, and whenever a Company is saved, an **Excise Tax** account is created under
   *Duties and Taxes* (next to ERPNext's VAT account) and set as the Company's
   *Default Excise Tax Account*.
2. When a Sales Invoice is saved, each item's rate is raised by its Item's excise rate. The rate
   before excise is kept on the line, so saving again never applies excise twice.
3. An **Excise Tax** row is added first in *Sales Taxes and Charges*. It is marked as included in
   the rate and uses each item's own excise rate, so the excise is shown once and not counted twice.
4. Taxes charged *On Net Total*, such as ERPNext's *Ethiopia Tax* VAT 15% template, move to
   *On Previous Row Total*, so VAT is charged on the excise-inclusive amount.

Example: 2 units at 100 ETB with a 10% excise rate and VAT 15%:

| | Amount (ETB) |
|---|---|
| Item rate (100 + 10% excise) | 110 x 2 = 220 |
| Net total (before excise) | 200 |
| Excise Tax (included in rate) | 20 |
| VAT 15% on 220 | 33 |
| **Grand total** | **253** |

The customization uses Frappe's `override_doctype_class` hook to extend ERPNext's own tax
engine. No Frappe or ERPNext files are modified.

### Ethiopian Payroll
- **Income Tax:** Progressive tax slabs per FDRE income tax proclamation (0% to 35%)
- **Employee Pension:** 7% of basic salary (deducted from employee pay)
- **Employer Pension:** 11% of basic salary (employer cost, not deducted from employee)
- **Net Salary:** Correctly accounts for pension exemption before income tax calculation

## Prerequisites

- Frappe Framework v16
- ERPNext v16
- Frappe HR (HRMS) v16

## Installation

```bash
bench get-app --branch version-16 erpnext
bench get-app --branch version-16 hrms
bench get-app https://github.com/Hermi-git/frappe-ethiopian-customizations.git

bench --site your-site.local install-app erpnext hrms ethiopian_customizations
bench --site your-site.local migrate
```

## Running with Docker

The image bundles Frappe, ERPNext, HRMS and this app, following frappe_docker's layered build.

```bash
docker compose build
docker compose up -d
```

The first start creates a site with all three apps installed, which takes a few minutes
(`docker compose logs -f create-site`). Then open http://localhost:8080 and log in as
`Administrator` / `admin`. Stop with `docker compose down` (add `-v` to delete the data).

## Development

Run the tests on a bench site that has `allow_tests` enabled:

```bash
bench --site your-site.local run-tests --app ethiopian_customizations
```

Lint and format with [ruff](https://docs.astral.sh/ruff/), which follows Frappe's conventions (tabs):

```bash
ruff check . && ruff format .
```

## CI/CD

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs on every pull request and every push to `main`:

| Job | What it checks |
|-----|----------------|
| Lint | `ruff check`, `ruff format --check`, Python compiles |
| Server Tests | Builds a Frappe v16 bench with MariaDB and Redis, installs ERPNext + HRMS + this app, runs the test suite |
| Docker Build & Smoke Test | Builds the image, starts the compose stack, checks the site responds and the app is installed |
| Publish Image | On `main` only, after all checks pass: pushes the image to `ghcr.io/hermi-git/frappe-ethiopian-customizations` |

## Example: Ethiopian Payroll Calculation

For an employee with **10,000 ETB basic salary**:

| Component | Amount (ETB) |
|-----------|-------------|
| Basic Salary | 10,000 |
| Employee Pension (7%) | -700 |
| Taxable Income | 9,300 |
| Income Tax (30% bracket - 955 deduction) | -1,835 |
| **Net Salary** | **7,465** |
| Employer Pension (11%, employer cost) | 1,100 |

## License

MIT
