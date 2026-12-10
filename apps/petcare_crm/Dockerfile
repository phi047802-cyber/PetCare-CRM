FROM frappe/erpnext:v15.76.0
USER root
COPY --chown=1000:0 . /home/frappe/frappe-bench/apps/petcare_crm
USER frappe
WORKDIR /home/frappe/frappe-bench
RUN env/bin/pip install --no-deps -e apps/petcare_crm
