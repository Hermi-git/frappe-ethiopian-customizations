# syntax=docker/dockerfile:1
# Based on frappe_docker's layered image: https://github.com/frappe/frappe_docker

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
		--verbose \
		/home/frappe/frappe-bench

WORKDIR /home/frappe/frappe-bench

RUN bench get-app --branch=${ERPNEXT_BRANCH} erpnext \
	&& bench get-app --branch=${HRMS_BRANCH} hrms

COPY --chown=frappe:frappe . apps/ethiopian_customizations

RUN ./env/bin/pip install --no-cache-dir -e apps/ethiopian_customizations \
	&& echo "ethiopian_customizations" >> sites/apps.txt \
	&& echo "{}" > sites/common_site_config.json \
	&& find apps -mindepth 1 -path "*/.git" | xargs rm -fr \
	&& chmod -R g=u /home/frappe/frappe-bench

FROM frappe/base:${FRAPPE_BRANCH}

ARG FRAPPE_DOCKER_REF=fb59606e4559f37d12cea0e140e149550b2f7d5e
ARG FRAPPE_DOCKER_RAW=https://raw.githubusercontent.com/frappe/frappe_docker/${FRAPPE_DOCKER_REF}/resources/core

USER frappe

COPY --from=builder --chown=frappe:0 /home/frappe/frappe-bench /home/frappe/frappe-bench

WORKDIR /home/frappe/frappe-bench

# Assets live in the image; the entrypoint links them into the sites volume at start
RUN chmod g=u /home/frappe/frappe-bench \
	&& cp -r sites/assets assets \
	&& rm -rf sites/assets

VOLUME ["/home/frappe/frappe-bench/sites", "/home/frappe/frappe-bench/logs"]

USER root
ADD --chmod=755 ${FRAPPE_DOCKER_RAW}/main-entrypoint.sh /usr/local/bin/entrypoint.sh
ADD --chmod=755 ${FRAPPE_DOCKER_RAW}/start.sh /usr/local/bin/start.sh
ADD --chmod=644 ${FRAPPE_DOCKER_RAW}/check-backend.js /usr/local/lib/check-backend.js

USER frappe
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["start.sh"]
