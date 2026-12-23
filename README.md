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
- **Income Tax:** monthly brackets of the Income Tax (Amendment) Proclamation No. 1395/2025,
  in force from 8 July 2025, shipped as the submitted Income Tax Slab
  *Ethiopia Employment Income Tax 2025*
- **Employee Pension:** 7% of basic salary, deducted from the employee's pay
- **Employer Pension:** 11% of basic salary, an HRMS *Employer Contribution*: shown on the slip
  and booked as an employer cost, never deducted from net pay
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

1. Fixtures add four Salary Components: *Basic Salary* (`BS`), *Employee Pension* (`EPEN`,
   `BS * 0.07`), *Employer Pension* (`ERPEN`, `BS * 0.11`) and *Employment Income Tax* (`EIT`,
   calculated from the tax slab).
2. On install and migrate, the Income Tax Slab is created with the brackets above, in ETB, and
   marked **Monthly Slab** (a custom checkbox).
3. HRMS normally projects a whole payroll year and spreads the tax across the months that are left.
   Ethiopian PAYE taxes each month on its own, and the projection gives the wrong amount for anyone
   whose slips don't cover a full year, such as a new hire's first month. For a monthly slab, the
   Salary Slip override taxes each slip on its own month's taxable pay.
4. The employee's 7% pension is **not** subtracted before tax: Ethiopian law allows no deductions
   from employment income. If your tax advisor decides otherwise, tick *Exempted from Income Tax*
   on the *Employee Pension* component and HRMS will exclude it.

Setup for a company: create a **Payroll Period** (Ethiopian fiscal year, 8 July – 7 July), a
**Salary Structure** with the four components, and a **Salary Structure Assignment** with the
employee's base salary and the *Ethiopia Employment Income Tax 2025* slab.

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
| Basic Salary (gross, taxable) | 10,000 |
| Income Tax: 10,000 × 25% − 850 | −1,650 |
| Employee Pension (7%) | −700 |
| **Net Salary** | **7,650** |
| Employer Pension (11%, employer cost, not deducted) | 1,100 |

## License

MIT
