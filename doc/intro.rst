============
Introduction
============

``openDAM`` is an open-source Python implementation of mixed-integer linear programming (MILP) formulations and solution algorithms for the European day-ahead electricity market coupling problem, reflecting the **2018** European and Italian market rules. It is based on scientific articles authored by Mehdi Madani, Mathieu Van Vyve, Iacopo Savelli, Antonio Giannitrapani, Simone Paoletti, Antonio Vicino, and Bertrand Cornélusse, in particular:

* Savelli, I., Cornélusse, B., Giannitrapani, A., Paoletti, S., & Vicino, A. (2018). A new approach to electricity market clearing with uniform purchase price and curtailable block orders. *Applied Energy*, 226, 618–630. `https://doi.org/10.1016/j.apenergy.2018.06.003 <https://doi.org/10.1016/j.apenergy.2018.06.003>`__

Limitations
===========

.. warning::

   **EU and Italian day-ahead market rules have changed substantially since 2018.** ``openDAM`` models the 2018 market design and does **not** implement the post-2018 Single Day-Ahead Coupling (SDAC / EUPHEMIA) and Italian MGP reforms:

   * **15-minute Market Time Unit (MTU)**: On **30 September 2025** (delivery day 1 October 2025), European SDAC transitioned from 60-minute to **15-minute** periods (96 quarter-hourly intervals per day and mixed 15/30/60-minute products). ``openDAM`` assumes hourly periods (e.g., 24 periods/day in the GME importer and block generator).
   * **Phase-out of the physical Italian PUN**: Starting **1 January 2025** (MASE Ministerial Decree of 18 April 2024 / ARERA), Italy abolished the endogenous Uniform Purchase Price (PUN) clearing constraint on GME's MGP; buyers now clear at zonal prices while GME publishes an ex-post volume-weighted **PUN Index GME** reference price. Italy also revised its bidding zones on **1 January 2021** (e.g., introducing the Calabria zone and removing legacy virtual limited-production poles).
   * **Flow-Based Market Coupling (FBMC)**: Core FBMC (June 2022) and Nordic FBMC (late 2024) replaced bilateral ATC-only coupling across large parts of Europe with PTDF/RAM critical-network-element constraints; ``openDAM`` models bilateral ATC interconnections only.
   * **Updated SDAC price caps**: The harmonized SDAC maximum clearing price increased from **+3,000 €/MWh** (the 2018 default in ``openDAM``) to **+4,000 €/MWh** (with automatic cap-adjustment rules).
   * **Newer EUPHEMIA order products**: Linked, exclusive, and loop block orders, scalable complex orders, and multi-MTU products are not supported.

In addition to the post-2018 regulatory changes above, the current implementation has the following structural limitations:

* Smart block structures (linked blocks, exclusive groups) and piecewise linear orders are not implemented.
* Price and volume indeterminacy tie-breaking rules are not implemented beyond merit-order / welfare precedence.
* ``PUN_DAM`` and ``COMPLEX_DAM`` are separate subclasses of ``DAM``, so PUN and complex orders cannot be combined directly in a single clearing instance.

Key Capabilities
================

* **Market data ingestion**: converts structured CSV tables into SQLite databases (:mod:`openDAM.dataio.create_dam_db_from_csv`), imports historical Italian MGP XML archives from GME (:mod:`openDAM.dataio.GME_xml_importer` — note that the links in the original 2018 paper are broken; see :ref:`obtaining-gme-data`), and generates synthetic curtailable profile block orders (:mod:`openDAM.dataio.generate_block_orders`).
* **Market clearing models**: builds and solves Pyomo 6 MILP models for:

  * The **Uniform Purchase Price (UPP / PUN)** with curtailable profile block orders (:class:`openDAM.model.pun_dam_model.PUN_DAM`).
  * **Iberian-style Complex Orders** with Minimum Income Condition (MIC), load-gradient ramping, and scheduled stops (:class:`openDAM.model.complex_order_model.COMPLEX_DAM`).

* **Modern Python 3 & Gurobi support**: modernized for Python 3.11+, Pyomo 6, pandas 2/3, and Gurobi (via ``gurobipy`` / Pyomo's ``gurobi_direct`` interface), while retaining optional CPLEX support.
* **Result export and visualization**: exports cleared prices, volumes, flows, block/complex surpluses, and PUN outcomes to CSV (:mod:`openDAM.dataio.dam_results_csv`) and plots zonal order curves (:mod:`openDAM.plot.plot_bids`).

Where to Go Next
================

* :doc:`architecture` — Codebase structure, data flow, SQLite schema, order hierarchy, and solver configuration.
* :doc:`mathematical_models` — Detailed formulation of ``PUN_DAM`` and ``COMPLEX_DAM`` with symbol-to-code mappings.
* :doc:`paper_reproduction` — Step-by-step reproduction of Sections 5.2 and 5.3 of Savelli et al. (2018) on January 2018 Italian MGP data.
* :doc:`modules` — Full Python API reference.
