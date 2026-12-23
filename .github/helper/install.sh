#!/bin/bash
# Builds a Frappe v16 bench with ERPNext, HRMS and this app, then creates `test_site`.
set -euo pipefail

FRAPPE_BRANCH=${FRAPPE_BRANCH:-version-16}
DB_ROOT_PASSWORD=${DB_ROOT_PASSWORD:-root}

cd ~

sudo apt-get update -qq
sudo apt-get install -y -qq redis-server mariadb-client libmariadb-dev libcups2-dev

pip install --quiet frappe-bench

bench init --skip-assets --frappe-branch "$FRAPPE_BRANCH" --python "$(which python)" frappe-bench

cd ~/frappe-bench

mariadb --host 127.0.0.1 --port 3306 -u root -p"$DB_ROOT_PASSWORD" -e "SET GLOBAL character_set_server = 'utf8mb4'"
mariadb --host 127.0.0.1 --port 3306 -u root -p"$DB_ROOT_PASSWORD" -e "SET GLOBAL collation_server = 'utf8mb4_unicode_ci'"

# Only Redis and the web server are needed for tests
sed -i 's/^watch:/# watch:/; s/^schedule:/# schedule:/; s/^socketio:/# socketio:/' Procfile

bench get-app --branch "$FRAPPE_BRANCH" --skip-assets erpnext
bench get-app --branch "$FRAPPE_BRANCH" --skip-assets hrms
bench get-app --skip-assets ethiopian_customizations "$GITHUB_WORKSPACE"
bench setup requirements --dev

bench start &> ~/frappe-bench/bench_start.log &
for port in 13000 11000; do
	timeout 60 bash -c "until redis-cli -p $port ping > /dev/null 2>&1; do sleep 1; done"
done

bench set-config -g db_host 127.0.0.1
bench new-site test_site \
	--db-root-username root \
	--db-root-password "$DB_ROOT_PASSWORD" \
	--admin-password admin \
	--mariadb-user-host-login-scope='%'

bench --site test_site install-app erpnext hrms ethiopian_customizations
bench --site test_site set-config allow_tests true
