# Módulo de ejemplo de la plantilla odoo-addons-template: muestra la estructura que se espera de un
# módulo (manifiesto, modelo, vistas, permisos de Odoo 19 y pruebas). Bórrelo o úselo de base al crear
# el repositorio (scripts/setup-repo.sh --sin-ejemplo lo quita).
{
    "name": "Módulo de ejemplo",
    "summary": "Ejemplo de estructura de un módulo de Eclosion IT",
    "version": "19.0.1.0.0",
    "category": "Hidden",
    "author": "ECLOSION SAS",
    "website": "https://www.eclosionit.com",
    "license": "OPL-1",
    "depends": ["base"],
    "data": [
        "security/ir.model.access.csv",
        "security/eclo_ejemplo_security.xml",
        "views/eclo_ejemplo_views.xml",
    ],
    "installable": True,
    "application": False,
}
