# syntax=docker/dockerfile:1
# Based on frappe_docker's layered image: https://github.com/frappe/frappe_docker
#
# Layer order is chosen for the build cache: the bench with Frappe, ERPNext and HRMS does not depend
# on this app's code, so it is only rebuilt when the versions below change. A commit to the app only
# rebuilds the small layers at the end.

ARG FRAPPE_BRANCH=version-16

FROM frappe/build:${FRAPPE_BRANCH} AS builder

ARG FRAPPE_BRANCH
ARG ERPNEXT_BRANCH=${FRAPPE_BRANCH}
ARG HRMS_BRANCH=${FRAPPE_BRANCH}

USER frappe

RUN bench init \
		--frappe-branch=${FRAPPE_BRANCH} \
		--no-procfile \
		--no-backups \
		--skip-redis-config-generation \
		/home/frappe/frappe-bench

WORKDIR /home/frappe/frappe-bench

RUN bench get-app --branch=${ERPNEXT_BRANCH} erpnext \
	&& bench get-app --branch=${HRMS_BRANCH} hrms

# Only the bench folder reaches the final image, so drop git history from it here. The built assets
# move out of sites/, which becomes a volume; the entrypoint links them back in at start.
RUN echo "{}" > sites/common_site_config.json \
	&& mv sites/assets assets \
	&& find apps -mindepth 1 -path "*/.git" -prune -exec rm -rf {} +

FROM frappe/base:${FRAPPE_BRANCH}

ARG FRAPPE_DOCKER_REF=fb59606e4559f37d12cea0e140e149550b2f7d5e
ARG FRAPPE_DOCKER_RAW=https://raw.githubusercontent.com/frappe/frappe_docker/${FRAPPE_DOCKER_REF}/resources/core

USER root
ADD --chmod=755 ${FRAPPE_DOCKER_RAW}/main-entrypoint.sh /usr/local/bin/entrypoint.sh
ADD --chmod=755 ${FRAPPE_DOCKER_RAW}/start.sh /usr/local/bin/start.sh
ADD --chmod=644 ${FRAPPE_DOCKER_RAW}/check-backend.js /usr/local/lib/check-backend.js

USER frappe
COPY --from=builder --chown=frappe:frappe /home/frappe/frappe-bench /home/frappe/frappe-bench
WORKDIR /home/frappe/frappe-bench

# This app has no frontend assets, so it only needs installing into the bench's Python environment
COPY --chown=frappe:frappe . apps/ethiopian_customizations
RUN ./env/bin/pip install --no-cache-dir --no-deps -e apps/ethiopian_customizations \
	&& echo "ethiopian_customizations" >> sites/apps.txt

VOLUME ["/home/frappe/frappe-bench/sites", "/home/frappe/frappe-bench/logs"]

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["start.sh"]
