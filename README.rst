=============
Documentation
=============

`Online documentation <https://bcornelusse.github.io/openDAM/>`__ is published on GitHub Pages.

Alternatively you can generate the documentation yourself with Sphinx:

::

    uv sync --extra docs
    uv run sphinx-apidoc -o doc/ openDAM/ -f --separate
    uv run sphinx-build -b html doc doc/_build/html

The HTML documentation is generated in ``doc/_build/html``.

============
Installation
============

1. Download the code from `Github <https://github.com/bcornelusse/openDAM>`__
2. Install Python 3.11+ and `uv <https://docs.astral.sh/uv/>`__, and ensure a valid Gurobi installation/license (``gurobi.lic``) is available.
3. Create the virtual environment and install dependencies (Pyomo, ``gurobipy``, pandas, numpy, matplotlib, lxml):

::

    uv sync --extra dev

The default solver is Gurobi via Pyomo's ``gurobi_direct`` interface (``gurobipy``). You can switch to CPLEX by passing ``--solver cplex`` or setting ``OPENDAM_SOLVER=cplex``.

=======================
Running the application
=======================

1. First, generate the SQLite database from the CSV files in ``data/``:

::

    uv run python openDAM/dataio/create_dam_db_from_csv.py -p data -d tests.sqlite3

2. Run ``openDAM`` from the project root with either ``--all`` or ``-c <DAY_ID>``:

::

    uv run python -m openDAM -p data -d tests.sqlite3 --all

3. Run the test suite with pytest:

::

    uv run pytest -v

.. gme-data-start

========
GME Data
========

.. warning::

   The direct download links used in the original 2018 paper and README are **broken** (returning HTTP 404). See the *Obtaining the Historical January 2018 GME Data* section in ``doc/paper_reproduction.rst`` (or the updated GME portal at https://www.mercatoelettrico.org/en-us/Home/Results/Electricity/MGP/Download) for step-by-step instructions to retrieve the historical XML archives.

The raw Italian market data required to run the model consists of 4 XML files per day ``YYYYMMDD``:

1. ``YYYYMMDDMGPOffertePubbliche.xml`` (or ``YYYYMMDDMGPOffertePubbliche.zip`` / ``YYYYMMDDMGP_OffertePubbliche.zip``), containing the public market bids and offers;
2. ``YYYYMMDDMGPLimitiTransito.xml``, containing the network transmission capacity limits;
3. ``YYYYMMDDMGPPrezzi.xml``, containing the official prices used for comparison;
4. ``YYYYMMDDMGPQuantita.xml``, containing the flows coming from non-GME zones.

Once downloaded into ``data/gme_201801/``, they can be imported into a SQLite database using ``GME_xml_importer.py``:

::

    uv run python openDAM/dataio/GME_xml_importer.py --split -p data/gme_201801 -d test.sqlite3 --from_date=20180110 --to_date=20180110

The ``--split`` option generates one problem per hourly period. You can then run from the project root:

::

    uv run python -m openDAM -p data/gme_201801 -d test.sqlite3 -c 2018011019 --pun_strategy=Advanced

See also ``uv run python openDAM/dataio/GME_xml_importer.py --help`` for further details.

.. gme-data-end

==============================
Generating random block orders
==============================

Random block orders can be added to a database by running ``uv run python openDAM/dataio/generate_block_orders.py``.
Parameters defining block properties must be modified directly inside this file (they are not accessible through command line arguments).
