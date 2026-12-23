from setuptools import setup, find_packages

with open("requirements.txt") as f:
    install_requires = f.read().strip().split("\n")

setup(
    name="ethiopian_customizations",
    version="0.1.0",
    description="Custom Frappe app for Ethiopian tax and payroll regulations on ERPNext",
    author="Hermela Andargie",
    author_email="andargiehermela1@gmail.com",
    packages=find_packages(),
    zip_safe=False,
    include_package_data=True,
    install_requires=install_requires,
)
