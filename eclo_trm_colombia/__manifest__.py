# Copyright 2026 Eclosion IT
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
{
    "name": "Colombia TRM Auto Update",
    "summary": "Daily official USD/COP exchange rate (TRM) from Superfinanciera, "
    "with datos.gov.co backup and history load",
    "version": "19.0.1.0.1",
    "category": "Accounting",
    "author": "Eclosion IT",
    "maintainers": ["EclosionIT"],
    "website": "https://www.eclosionit.com/en/odoo/apps/trm-colombia",
    "support": "info@eclosionit.com",
    "license": "LGPL-3",
    "depends": ["account"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron_data.xml",
        "wizard/trm_history_wizard_views.xml",
        "views/res_config_settings_views.xml",
        "views/res_currency_rate_views.xml",
    ],
    "images": ["static/description/banner.png"],
    "installable": True,
    "application": False,
}
