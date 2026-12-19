========================
Colombia TRM Auto Update
========================

.. |badge1| image:: https://img.shields.io/badge/license-LGPL--3-blue.png
    :target: https://www.gnu.org/licenses/lgpl-3.0-standalone.html
    :alt: License: LGPL-3
.. |badge2| image:: https://img.shields.io/badge/github-EclosionIT%2Fodoo--apps-lightgray.png?logo=github
    :target: https://github.com/EclosionIT/odoo-apps/tree/20.0/eclo_trm_colombia
    :alt: EclosionIT/odoo-apps

|badge1| |badge2|

Writes the official Colombian exchange rate (TRM, *Tasa Representativa del Mercado*) as the USD rate
of every company whose currency is the Colombian peso, every day.

* Main source: the web service of the Superintendencia Financiera de Colombia, which certifies the TRM.
* Backup source: the TRM dataset of datos.gov.co, the Colombian open data portal.
* One rate per calendar day: weekends and holidays get the TRM in force on that day. Odoo 20 applies
  a rate from the day after its date, so the TRM valid on a day is stored on the day before.
* Rates typed or imported by hand are kept unless "Replace rates typed by hand" is enabled.
* A wizard loads the official TRM for a date range.
* If no source answers, nothing is written: the error is logged and shown in Settings.

Works on Odoo Community and Enterprise and needs no extra Python package.

**Table of contents**

.. contents::
   :local:

Configuration
=============

#. Activate the USD currency (*Invoicing > Configuration > Currencies*).
#. Go to *Invoicing > Configuration > Settings > Currencies*. The *Colombian TRM* block is shown for
   companies whose currency is COP.
#. Enable it, choose the main source and whether to ask the other source when the main one fails,
   and save.
#. The scheduled action *Colombia TRM: update USD rate* runs every day at 06:00 Colombia time
   (11:00 UTC). Change its time in *Settings > Technical > Scheduled Actions* if needed.

Only users in the *Accounting / Administrator* group can change these settings or run the update.
Odoo reserves the settings page itself to users with *Administration / Settings* rights: an
accounting administrator without them loads past rates from *Invoicing / Accounting >
Configuration > Accounting > Load TRM History*, and the daily update runs on its own.

Usage
=====

* *Update now* in the settings fetches today's TRM at once and shows the result.
* *Load history* (also in *Invoicing > Configuration > Accounting > Load TRM History*) loads the TRM
  of every day in a date range from datos.gov.co.
* The *TRM Source* column of the currency rates tells which service wrote each rate. Editing a rate
  by hand clears it, so the automatic update keeps that rate.

On Odoo Enterprise, if Odoo's own automatic currency rates are also enabled, keep only one of them
updating USD.

Known issues / Roadmap
======================

* Only the USD rate is written. Other currencies keep using their own rates.
* Branches (child companies) use the rates of their main company, as in standard Odoo.

Changelog
=========

See `CHANGELOG.md <CHANGELOG.md>`_.

Bug Tracker
===========

Bugs are tracked on `GitHub Issues <https://github.com/EclosionIT/odoo-apps/issues>`_. Please check
whether your issue has already been reported before opening a new one.

Credits
=======

Authors
-------

* Eclosion IT

Maintainers
-----------

This module is maintained by `Eclosion IT <https://eclosionit.com>`_. Product page:
https://www.eclosionit.com/en/odoo/apps/trm-colombia
For questions, bug reports and ideas write to `info@eclosionit.com <mailto:info@eclosionit.com>`_.
