=======================
Architecture & Codebase
=======================

This page explains how ``openDAM`` organizes market data, builds optimization models, interfaces with Gurobi/CPLEX, and writes clearing results.

End-to-End Pipeline
===================

Every clearing run follows a five-stage pipeline orchestrated by :func:`openDAM.__main__.run` (or :mod:`scripts.reproduce_paper`):

.. code-block:: text

   CSV files (data/*.csv)  ──▶ create_dam_db_from_csv ──┐
                                                         ▼
   GME XML/ZIP archives    ──▶ GME_xml_importer      ──▶ SQLite DB (tests.sqlite3 / gme_*.sqlite3)
                                                         │
   Synthetic blocks        ──▶ generate_block_orders ────┘
                                                         │
                                                         ▼
                                                Loader.read_day(day_id)
                                                         │
                              ┌──────────────────────────┴──────────────────────────┐
                              ▼                                                     ▼
                    PUN_DAM (if PUNORDERS)                            COMPLEX_DAM (otherwise)
                              │                                                     │
                              └──────────────────────────┬──────────────────────────┘
                                                         ▼
                                       Pyomo ConcreteModel + Gurobi (gurobi_direct)
                                                         │
                                                         ▼
                                            CSV_writer (results*/ *_PD.csv)

Package Layout
==============

* ``openDAM/__main__.py`` — CLI entry point (``python -m openDAM`` or ``openDAM`` script). Supports ``--case`` / ``--all``, ``--pun_strategy {Simple,NEOS,Advanced}``, and ``--solver {gurobi,cplex}``.
* ``openDAM/conf/options.py`` — Global configuration flags (``SPLIT``, ``BINARY_EXP_NUMBER``, ``EPS``, ``PUN_IMBALACE_TOL_LB/UB``, ``APPLY_MIC``, ``APPLY_LOAD_GRADIENT``, ``APPLY_SCHEDULED_STOP``), solver instantiation, and solver-agnostic tolerance/gap/solution helpers.
* ``openDAM/model/`` — Domain objects and Pyomo MILP models:

  * :class:`~openDAM.model.dam.DAM` — Abstract base class managing the :class:`~openDAM.model.OrdersBook.OrdersBook`, zones, curves, blocks, and network connections.
  * :class:`~openDAM.model.pun_dam_model.PUN_DAM` — MILP reformulation for Uniform Purchase Price (PUN) + curtailable profile block orders, plus the 3-phase Advanced Solution Method (ASM).
  * :class:`~openDAM.model.complex_order_model.COMPLEX_DAM` — Primal-dual MILP for Iberian-style complex orders (MIC, ramping, scheduled stops) and block bids.
  * Order classes: :class:`~openDAM.model.Bid.Bid`, :class:`~openDAM.model.SinglePeriodBid.SinglePeriodBid`, :class:`~openDAM.model.StepCurve.StepCurve`, :class:`~openDAM.model.BlockBid.BlockBid`, :class:`~openDAM.model.ComplexOrder.ComplexOrder`, :class:`~openDAM.model.PunOrder.PunOrder`, and :class:`~openDAM.model.OrdersBook.OrdersBook`.
  * Grid classes: :class:`~openDAM.model.Zone.Zone` and :class:`~openDAM.model.Line.Line`.

* ``openDAM/dataio/`` — SQLite schema creation, CSV/GME XML importers (see :ref:`obtaining-gme-data` for retrieving historical GME files since the 2018 paper links are broken), random block generator, DB loader, and CSV result writer.
* ``openDAM/plot/plot_bids.py`` — :class:`~openDAM.plot.plot_bids.BidPlotter` for rendering supply/demand/PUN step curves per zone.
* ``openDAM/test/`` — ``pytest`` / ``unittest`` suites covering complex orders (Days 1–2), PUN + block orders (Days 3–5), and the end-to-end CLI pipeline.
* ``scripts/reproduce_paper.py`` — Parallelized runner for regenerating Sections 5.2 and 5.3 of Savelli et al. (2018).

Order Class Hierarchy
=====================

All market orders inherit from :class:`~openDAM.model.Bid.Bid` and implement ``collect()``, which flattens a submitted bid into atomic items appended to :class:`~openDAM.model.OrdersBook.OrdersBook`:

.. list-table::
   :header-rows: 1
   :widths: 22 10 68

   * - Class
     - ``type``
     - Role in ``OrdersBook``
   * - :class:`~openDAM.model.SinglePeriodBid.SinglePeriodBid`
     - ``'SB'``
     - Atomic hourly step segment with signed ``volume`` (> 0 supply, < 0 demand) and ``price``.
   * - :class:`~openDAM.model.StepCurve.StepCurve`
     - ``'B'``
     - Converts cumulative ``(quantity, price)`` breakpoints into consecutive ``SinglePeriodBid`` objects via ``collect()``.
   * - :class:`~openDAM.model.BlockBid.BlockBid`
     - ``'BB'``
     - Multi-period profile block order with hourly ``volumes`` dict, limit ``price``, and minimum acceptance ratio ``min_acceptance_ratio``.
   * - :class:`~openDAM.model.PunOrder.PunOrder`
     - ``'PO'``
     - Demand order subject to the Uniform Purchase Price with explicit ``merit_order``, ``volume``, and ``price``.
   * - :class:`~openDAM.model.ComplexOrder.ComplexOrder`
     - ``'CO'``
     - Bundles per-period ``StepCurve`` objects alongside ``FT``, ``VT``, ``ramp_up``, ``ramp_down``, and ``SSperiods``; ``collect()`` expands sub-orders into ``OrdersBook`` and records their indices via ``set_ids()``.

``Loader.read_day(day)`` queries SQLite for the requested ``DAY_ID`` and automatically instantiates :class:`~openDAM.model.pun_dam_model.PUN_DAM` when ``pun_orders`` is non-empty, or :class:`~openDAM.model.complex_order_model.COMPLEX_DAM` otherwise (asserting that both are not active simultaneously).

SQLite Database Schema
======================

Databases created by :mod:`openDAM.dataio.create_dam_db_from_csv` or :mod:`openDAM.dataio.GME_xml_importer` use 11 core tables indexed by ``DAY_ID``, plus 2 optional GME reference tables for validation:

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Table
     - Columns & Purpose
   * - ``DAYS``
     - ``DAY_ID, NPERIODS`` — Market day (or ``YYYYMMDDHH`` when ``--split`` is used) and horizon length (24 or 1).
   * - ``ZONES``
     - ``DAY_ID, ZONE_ID, NAME, MINIMUMPRICE, MAXIMUMPRICE`` — Bidding zones and price caps.
   * - ``LINES``
     - ``DAY_ID, LINE_ID, ZONE_FROM, ZONE_TO`` — Directed inter-zonal interconnections.
   * - ``LINE_DATA``
     - ``DAY_ID, LINE_ID, PERIOD, CAPACITY_DOWN, CAPACITY_UP`` — Hourly ATC limits in reverse and forward directions.
   * - ``CURVES``
     - ``DAY_ID, CURVE_ID, ZONE_ID, PERIOD, TYPE`` — Stepwise ``SUPPLY`` or ``DEMAND`` curve headers.
   * - ``CURVE_DATA``
     - ``DAY_ID, CURVE_ID, POSITION, QUANTITY, PRICE`` — Breakpoints forming each step curve.
   * - ``PUNORDERS``
     - ``DAY_ID, PUN_ID, ZONE_ID, PERIOD, MERIT_ORDER, VOLUME, PRICE`` — UPP demand orders (``PUN_ZONES`` excluding ``UP_*`` pumping units).
   * - ``BLOCKS``
     - ``DAY_ID, BLOCK_ID, ZONE_ID, PRICE, MIN_RATIO`` — Curtailable profile block order headers.
   * - ``BLOCK_DATA``
     - ``DAY_ID, BLOCK_ID, PERIOD, QUANTITY`` — Hourly offered quantities for each block order.
   * - ``COMPLEXORDERS``
     - ``DAY_ID, COMPLEX_ID, ZONE_ID, TYPE, FIXED_TERM, VARIABLE_TERM, RAMP_UP, RAMP_DOWN, SCHEDULED_STOP_PERIODS`` — Complex order attributes.
   * - ``COMPLEXORDER_DATA``
     - ``DAY_ID, COMPLEX_ID, PERIOD, POSITION, QUANTITY, PRICE`` — Hourly step curves belonging to each complex order.
   * - ``REAL_PRICES`` *(GME)*
     - Official GME zonal prices and ``PUN`` per day and hour for accuracy verification.
   * - ``AWARDED_PUN`` *(GME)*
     - Official GME ``AWARDED_QUANTITY`` per ``PUN_ID`` for order-level cleared volume verification.

Solver Integration (Gurobi & CPLEX)
===================================

``openDAM.conf.options`` configures Pyomo's ``gurobi_direct`` interface (backed in-process by ``gurobipy``, avoiding Gurobi 12/13's removal of ``gurobi.sh``):

* **Parameter mapping**: ``TimeLimit = 1500``, ``MIPGap = 1e-6``, ``MIPFocus = 1``, ``IntFeasTol = 1e-9`` (Gurobi's minimum allowed integrality tolerance; CPLEX used ``0``), ``OptimalityTol = 1e-9``, and ``FeasibilityTol = 1e-9``.
* **Tolerance relaxation**: On large real GME instances with tight ``1e-9`` tolerances, Gurobi can report ``infeasible`` or ``infeasibleOrUnbounded``. Both :meth:`~openDAM.model.pun_dam_model.PUN_DAM.simple_solve` and Phase 3 of :meth:`~openDAM.model.pun_dam_model.PUN_DAM.advanced_solve` catch this and automatically retry with ``OptimalityTol = 1e-6`` and ``FeasibilityTol = 1e-6``, then restore the previous tolerances.
* **In-memory MIP starts**: Under ``gurobi_direct``, Phase 2 of ``advanced_solve`` solves the restricted price-window MILP and loads variable values directly onto the Pyomo model via ``model.solutions.load_from(results)``. Phase 3 unfixes the window and calls ``solve(..., warmstart=True)`` without writing intermediate ``.sol`` files.
* **Solution checks**: Because Pyomo's direct solver plugin does not populate ``len(model.solutions)``, ``options.has_solution(results)`` inspects ``results.solver.termination_condition`` and ``options.get_absolute_gap(results)`` computes ``abs(upper_bound - lower_bound)`` from ``results.problem``.
