.. include:: ../README.rst
   :end-before: .. gme-data-start

========
GME Data
========

.. warning::

   The direct download links used in the original 2018 paper and README are **broken** (returning HTTP 404). Follow :ref:`obtaining-gme-data` in :doc:`paper_reproduction` to retrieve the historical January 2018 XML archives from GME's updated portal.

The raw Italian market data required to run the model consists of 4 XML files per day ``YYYYMMDD``:

1. ``YYYYMMDDMGPOffertePubbliche.xml`` (or ``YYYYMMDDMGPOffertePubbliche.zip`` / ``YYYYMMDDMGP_OffertePubbliche.zip``), containing the public market bids and offers;
2. ``YYYYMMDDMGPLimitiTransito.xml``, containing the network transmission capacity limits;
3. ``YYYYMMDDMGPPrezzi.xml``, containing the official prices used for comparison;
4. ``YYYYMMDDMGPQuantita.xml``, containing the flows coming from non-GME zones.

Once downloaded into ``data/gme_201801/``, they can be imported into a SQLite database using :mod:`openDAM.dataio.GME_xml_importer`:

.. code-block:: bash

   uv run python openDAM/dataio/GME_xml_importer.py --split -p data/gme_201801 -d test.sqlite3 --from_date=20180110 --to_date=20180110

The ``--split`` option generates one problem per hourly period. You can then run from the project root:

.. code-block:: bash

   uv run python -m openDAM -p data/gme_201801 -d test.sqlite3 -c 2018011019 --pun_strategy=Advanced

See also ``uv run python openDAM/dataio/GME_xml_importer.py --help`` for further details.

.. include:: ../README.rst
   :start-after: .. gme-data-end
