FROM frappe/erpnext:v15.76.0
USER root
COPY --chown=1000:0 . /home/frappe/frappe-bench/apps/petcare_crm
USER frappe
WORKDIR /home/frappe/frappe-bench
RUN env/bin/pip install --no-deps -e apps/petcare_crm
# The host-only 127.0.0.1:8088 URL is unreachable from the Socket.IO container.
# Use the internal frontend only for server-side session verification.
RUN sed -i 's#return socket.request.headers.origin + path;#return (process.env.PETCARE_SOCKETIO_AUTH_ORIGIN || socket.request.headers.origin) + path;#' apps/frappe/realtime/utils.js \
    && grep -q PETCARE_SOCKETIO_AUTH_ORIGIN apps/frappe/realtime/utils.js
