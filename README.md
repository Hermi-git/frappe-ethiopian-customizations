# Ethiopian Customizations for ERPNext

A custom Frappe application that extends ERPNext and Frappe HR with Ethiopian tax and payroll regulations.

## Features

### Excise Tax on Sales Invoice
- Custom fields (`custom_hsn`, `custom_excise_rate`) on the Item DocType
- Automatic excise tax calculation: `New Rate = Old Rate + (Old Rate x Excise Rate)`
- Excise tax integration into the Sales Invoice tax table alongside VAT 15%

### Ethiopian Payroll
- **Income Tax:** Progressive tax slabs per FDRE income tax proclamation (0% to 35%)
- **Employee Pension:** 7% of basic salary (deducted from employee pay)
- **Employer Pension:** 11% of basic salary (employer cost, not deducted from employee)
- **Net Salary:** Correctly accounts for pension exemption before income tax calculation

## Installation

```bash
# Get the app
bench get-app https://github.com/Hermi-git/frappe-ethiopian-customizations.git

# Install on your site
bench --site your-site.local install-app ethiopian_customizations

# Run migrations
bench --site your-site.local migrate
```

## Prerequisites

- Frappe Framework
- ERPNext
- Frappe HR (HRMS)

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
