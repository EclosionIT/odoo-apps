# Imagen de pruebas local: la oficial de Odoo de la serie (la misma del CI) más requirements.txt.
# La serie la pasa el Makefile (ODOO_SERIES); no la cambie aquí.
ARG ODOO_IMAGE
FROM ${ODOO_IMAGE}
USER root
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /tmp/requirements.txt \
    || pip3 install --no-cache-dir -r /tmp/requirements.txt
USER odoo
