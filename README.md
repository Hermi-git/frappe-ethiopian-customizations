# Ethiopian Customizations for ERPNext

[![CI/CD](https://github.com/Hermi-git/frappe-ethiopian-customizations/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Hermi-git/frappe-ethiopian-customizations/actions/workflows/ci.yml)

A standalone Frappe app that adds Ethiopian excise tax and Ethiopian payroll to ERPNext and
Frappe HR. It extends the standard apps only through hooks, fixtures and class overrides. No
Frappe, ERPNext or HRMS files are modified.

| Part | Where it lives |
|------|----------------|
| Custom app on Frappe + ERPNext + Frappe HR | `ethiopian_customizations/hooks.py`, [Dockerfile](Dockerfile), [compose.yaml](compose.yaml) |
| Excise tax on Sales Invoice | [excise_tax/](ethiopian_customizations/excise_tax), [overrides/sales_invoice.py](ethiopian_customizations/overrides/sales_invoice.py) |
| Ethiopian payroll (income tax, pensions, net salary) | [payroll/](ethiopian_customizations/payroll), [overrides/salary_slip.py](ethiopian_customizations/overrides/salary_slip.py), [fixtures/](ethiopian_customizations/fixtures) |
| Tests and CI/CD | [tests/](ethiopian_customizations/tests), [.github/workflows/ci.yml](.github/workflows/ci.yml) |

## Features

### Excise Tax on Sales Invoice

- Custom fields **HSN Code** (`custom_hsn`) and **Excise Rate** (`custom_excise_rate`, a percentage) on the
  Item DocType, in its **Tax** tab
- Each item's rate is raised by its excise rate: `New Rate = Old Rate + (Old Rate × Excise Rate)`.
  All later calculations (amounts, taxes, totals, ledger) use the new rate.
- An **Excise Tax** row in the Sales Invoice tax table, next to ERPNext's VAT 15%

How it works:

1. After install and on every migrate, and whenever a Company is saved, an **Excise Tax** account
   is created under *Duties and Taxes* (next to ERPNext's VAT account). It is set as the Company's
   *Default Excise Tax Account*.
2. When a Sales Invoice is saved, each item's rate is raised by its Item's excise rate. The rate
   before excise is kept on the line (*Rate Before Excise*), so saving again never applies excise
   twice. Returns keep the excise rate of the original invoice.
3. An **Excise Tax** row is added first in *Sales Taxes and Charges*. It is marked as included in
   the rate and uses each item's own excise rate, so the excise is shown once and never counted
   twice.
4. Taxes charged *On Net Total*, such as ERPNext's *Ethiopia Tax* VAT 15% template, switch to
   *On Previous Row Total*, so VAT is charged on the excise-inclusive amount.

Example: 2 units at 100 ETB with a 10% excise rate and VAT 15%:

| | Amount (ETB) |
|---|---|
| Item rate (100 + 10% excise) | 110 × 2 = 220 |
| Net total (before excise) | 200 |
| Excise Tax (included in rate) | 20 |
| VAT 15% on 220 | 33 |
| **Grand total** | **253** |

The Sales Invoice class is extended through Frappe's `override_doctype_class` hook. The excise
steps run inside ERPNext's own `calculate_taxes_and_totals` engine.

### Ethiopian Payroll

- **Income Tax:** the monthly brackets of the Income Tax (Amendment) Proclamation No. 1395/2025,
  in force from 8 July 2025, shipped as the submitted Income Tax Slab
  *Ethiopia Employment Income Tax 2025*
- **Employee Pension:** 7% of basic salary, deducted from the employee's pay
- **Employer Pension:** 11% of basic salary, an HRMS *Employer Contribution*. It shows on the slip
  as an employer cost and is never deducted from net pay.
- **Net Salary:** gross pay − employee pension − income tax

| Monthly taxable income (ETB) | Rate | Quick deduction (ETB) |
|------------------------------|------|-----------------------|
| 0 – 2,000 | 0% | 0 |
| 2,001 – 4,000 | 15% | 300 |
| 4,001 – 7,000 | 20% | 500 |
| 7,001 – 10,000 | 25% | 850 |
| 10,001 – 14,000 | 30% | 1,350 |
| Over 14,000 | 35% | 2,050 |

How it works:

1. Fixtures add four Salary Components:
   - *Basic Salary* (`BS`)
   - *Employee Pension* (`EPEN`, `BS * 0.07`)
   - *Employer Pension* (`ERPEN`, `BS * 0.11`)
   - *Employment Income Tax* (`EIT`, calculated from the tax slab)
2. After install and on every migrate, the Income Tax Slab is created in ETB with the brackets
   above and marked **Monthly Slab** (a custom checkbox).
3. HRMS normally projects tax over a whole payroll year and spreads it across the months that are
   left. Ethiopian PAYE taxes each month on its own, and the projection gives the wrong amount for
   anyone whose slips don't cover a full year, such as a new hire's first month. For a monthly
   slab, the Salary Slip override taxes each slip on that month's taxable pay.
4. The employee's 7% pension is **not** subtracted before tax, because Ethiopian law allows no
   deductions from employment income. If your tax advisor decides otherwise, tick *Exempted from
   Income Tax* on the *Employee Pension* component and HRMS will leave it out of taxable pay.

Example: an employee with a **10,000 ETB** basic salary:

| Component | Amount (ETB) |
|-----------|-------------|
| Basic Salary (gross, taxable) | 10,000 |
| Income Tax: 10,000 × 25% − 850 | −1,650 |
| Employee Pension (7%) | −700 |
| **Net Salary** | **7,650** |
| Employer Pension (11%, employer cost, not deducted) | 1,100 |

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

## Trying it out

Finish the setup wizard first (country **Ethiopia**, currency **ETB**). ERPNext then creates the
*Ethiopia Tax* VAT 15% template.

**Excise tax**

1. Open an Item and, in its **Tax** tab, set an *HSN Code* and an *Excise Rate*, for example 10%.
2. Create a Sales Invoice for that item at 100 ETB and pick the *Ethiopia Tax* template.
3. Save. The rate becomes 110, and *Sales Taxes and Charges* shows *Excise Tax* first, then VAT
   on the excise-inclusive amount.

**Payroll**

1. Create a **Payroll Period** covering the Ethiopian fiscal year (8 July – 7 July), and a
   **Holiday List** for the company.
2. Create a **Salary Structure**:
   - Earnings: *Basic Salary*
   - Deductions: *Employee Pension* and *Employment Income Tax*
   - Employer contributions: *Employer Pension*
3. Submit a **Salary Structure Assignment** with the employee's base salary and the
   *Ethiopia Employment Income Tax 2025* slab.
4. Create a **Salary Slip**. At a 10,000 ETB base, the slip shows the figures in the example above.

## Project structure

```
ethiopian_customizations/
├── hooks.py                 # fixtures, after_sync/after_migrate, class overrides, doc events
├── fixtures/
│   ├── custom_field.json     # Item, Sales Invoice Item, Company, Income Tax Slab fields
│   └── salary_component.json # Basic Salary, pensions, Employment Income Tax
├── excise_tax/
│   ├── calculator.py         # ExciseTaxesAndTotals: rates and the Excise Tax row
│   └── setup.py              # Excise Tax account, Item validation
├── payroll/
│   └── income_tax.py         # 2025 tax slab and monthly tax calculation
├── overrides/
│   ├── sales_invoice.py      # ExciseSalesInvoice
│   └── salary_slip.py        # EthiopianSalarySlip
└── tests/                    # installation, excise and payroll tests
```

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

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs on every pull request
and every push to `main`:

| Job | What it checks |
|-----|----------------|
| Lint | `ruff check`, `ruff format --check`, that the Python compiles |
| Server Tests | Builds a Frappe v16 bench with MariaDB and Redis, installs ERPNext + HRMS + this app on a fresh site, runs the test suite |
| Docker Build & Smoke Test | Builds the image, starts the compose stack, checks that the site responds and the app is installed. On `main`, pushes the tested image to `ghcr.io/hermi-git/frappe-ethiopian-customizations` tagged with the commit (`sha-…`) |
| Publish Image | On `main` only, after all checks pass: tags that same image `latest`, without building it again |

A newer push to a branch cancels that branch's older run.

The Docker build is cached: the layer with Frappe, ERPNext and HRMS doesn't depend on this
app's code, so it is reused from `main`'s cache, and a commit to the app only rebuilds a few
small layers.

## References

- [EY: Ethiopia issues a new income tax proclamation (No. 1395/2025)](https://taxnews.ey.com/news/2025-2542-ethiopia-issues-a-new-income-tax-proclamation)
- [Chambers: What's changed under Ethiopia's Income Tax Amendment Proclamation No. 1395/2025](https://chambers.com/articles/what-s-changed-under-ethiopia-s-new-income-tax-amendment-proclamation-no-1395-2025)
- [PwC Worldwide Tax Summaries: Ethiopia, individual deductions](https://taxsummaries.pwc.com/ethiopia/individual/deductions)
- [PwC Worldwide Tax Summaries: Ethiopia, other taxes (pension contributions)](https://taxsummaries.pwc.com/ethiopia/individual/other-taxes)

## License

MIT. See [license.txt](license.txt).
