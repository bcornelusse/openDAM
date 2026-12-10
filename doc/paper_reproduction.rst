==========================================
Reproducing Savelli et al. (2018) Results
==========================================

This guide documents the reproduction of Sections 5.2 and 5.3 from:

   Savelli, I., Cornélusse, B., Giannitrapani, A., Paoletti, S., & Vicino, A. (2018). A new approach to electricity market clearing with uniform purchase price and curtailable block orders. *Applied Energy*, 226, 618–630. `https://doi.org/10.1016/j.apenergy.2018.06.003 <https://doi.org/10.1016/j.apenergy.2018.06.003>`__

All experiments below were reproduced in Python 3.12 with Pyomo 6.11.0 and **Gurobi 13.0.4** (``gurobi_direct``) on an Apple M3 Pro (12 cores) and compared against the original 2018 results (Python 2.7, Pyomo 5.2, **CPLEX 12.5** on an 8-core Intel Xeon E5-2630 v3).

.. _obtaining-gme-data:

Obtaining the Historical January 2018 GME Data
==============================================

.. warning::

   The direct download links used in the original 2018 paper and README (``/It/WebServerDataStore/...`` and ``DownloadDati.aspx?val=OfferteFree_Pubbliche``) are **broken** and now return HTTP 404.

Historical January 1–31, 2018 XML archives remain publicly downloadable without login or CAPTCHA from GME's updated portal:

   https://www.mercatoelettrico.org/en-us/Home/Results/Electricity/MGP/Download

To stage the dataset for :mod:`openDAM.dataio.GME_xml_importer` and ``scripts/reproduce_paper.py``:

1. Accept the GME terms-of-use modal and download for ``01/01/2018`` – ``31/01/2018``:

   * **Prices** (``Prezzi``) — date-range ZIP containing ``20180101MGPPrezzi.xml`` .. ``20180131MGPPrezzi.xml``
   * **Transmission Limits** (``LimitiTransito``) — date-range ZIP containing ``20180101MGPLimitiTransito.xml`` .. ``20180131MGPLimitiTransito.xml``
   * **Volumes** (``Quantita``) — date-range ZIP containing ``20180101MGPQuantita.xml`` .. ``20180131MGPQuantita.xml``
   * **Public Domain** (``OffertePubbliche``) — 31 daily ZIP files ``20180101MGPOffertePubbliche.zip`` .. ``20180131MGPOffertePubbliche.zip`` (also accepted with the portal's ``MGP_OffertePubbliche.zip`` underscore naming).

2. Unzip the ``Prezzi``, ``LimitiTransito``, and ``Quantita`` archives and place all files into ``data/gme_201801/``.

Running the Reproduction Script
===============================

The script ``scripts/reproduce_paper.py`` automates database construction, block generation, solving, and figure/table export:

.. code-block:: bash

   # Reproduce Section 5.3 (Jan 1, 2018 + 50 curtailable block orders -> Tables 1 & 2)
   uv run python scripts/reproduce_paper.py --section 5.3

   # Reproduce Section 5.2 (all 744 hourly problems, Jan 1-31, 2018 -> Figure 7)
   uv run python scripts/reproduce_paper.py --section 5.2 --workers 6 --threads 2

   # Or run both in one invocation (outputs written to data/paper_results/)
   uv run python scripts/reproduce_paper.py --section both --workers 6 --threads 2

   # If retrying any failed hours after reusing cached results in section52_hourly.csv
   uv run python scripts/reproduce_paper.py --section 5.2 --workers 6 --threads 2 --retry-failed

Section 5.2: Real Italian Data (January 1–31, 2018, 744 Hours)
==============================================================

Summary Comparison
------------------

.. list-table::
   :header-rows: 1
   :widths: 42 29 29

   * - Metric
     - Paper (2018, CPLEX 12.5)
     - Reproduced (2026, Gurobi 13.0.4)
   * - Hourly problems solved
     - 744 / 744
     - **744 / 744** (0 failed)
   * - Total market orders
     - 1,801,652
     - **1,801,652** (exact match)
   * - Avg. binary variables per hour
     - 985
     - **985.0** (max 1,239)
   * - Avg. solve time per hour
     - 8.74 s
     - **2.812 s** (2 threads/worker)
   * - Max solve time (hour)
     - 74.60 s (``2018012420``)
     - **72.593 s** (``2018012420``)
   * - Binary expansion active (:math:`\exists u^d_{tk} = 1`)
     - 9 / 744 (1.21%)
     - **6 / 744** (0.81%)
   * - Median :math:`|\text{PUN}_{\text{model}} - \text{PUN}_{\text{real}}|`
     - —
     - **0.000044 €/MWh** (714/744 within ``1e-3``)
   * - Exact cleared PUN quantities (``<= 1e-4``)
     - 744 / 744
     - **739 / 744** (742/744 within ``1e-2``)

Regenerated Figure 7
--------------------

.. figure:: _static/figure7.png
   :alt: Binary variables and Gurobi solve time across 744 hourly problems of January 2018
   :align: center
   :width: 95%

   Regenerated Figure 7: Number of binary variables (blue bars, left axis) and Gurobi solve time in seconds (red line, right axis) across all 744 hourly problems from January 1st to 31st, 2018.

Technical Notes on Section 5.2
------------------------------

* **Tolerance relaxation**: Under ``1e-9`` tolerances on real GME data, Gurobi can return ``infeasibleOrUnbounded`` due to strong-duality scaling; ``simple_solve`` and ASM Phase 3 automatically relax to ``1e-6`` and restore ``1e-9`` afterward.
* **ASM Phase 1 fallback**: On two hours (``2018012902`` and ``2018012908``), the PUN-relaxed LP in ASM Phase 1 was infeasible. Falling back directly to ``simple_solve`` solved both hours to optimality in ``1.36 s`` and ``2.96 s`` with ``0.000000`` PUN quantity discrepancy.
* **ATM tie-breaking & UPP error tolerance**: On ``2018010805`` (``PUN = 25.00 €/MWh``) and ``2018012413`` (``PUN = 46.36 €/MWh``), Gurobi chose an alternative optimal dispatch among tied at-the-money orders while producing the exact same PUN price and total cleared PUN volume (``21.841 MWh`` across the 6 tied orders in ``2018012413``). Hours where ``|PUN_model - PUN_real|`` exceeds ``1e-3`` (up to ``0.854 €/MWh``) reflect GME's allowed error tolerance :math:`\kappa_t \in [-1, 5]`.

Section 5.3: January 1, 2018 + 50 Curtailable Block Orders
==========================================================

Summary Comparison
------------------

* **Problem size**: ``19,246`` PUN demand orders, ``414`` non-PUN demand orders, ``34,927`` supply orders, and ``50`` curtailable profile block orders (25 in ``SICI``, 25 in ``SVIZ``, hours 9–20, MAR = 10%, ``seed = 1984``) — matching the paper's exact order counts.
* **Model size**: ``80,946`` initial binary variables, reduced to ``23,846`` after fixing 3,000 €/MWh orders.
* **Solve time**: **93.36 s** with Gurobi 13.0.4 (12 threads), compared to **848.79 s** in 2018 on CPLEX 12.5 (~9.1x speedup).
* **Optimality & market rules**: Social welfare ``1,710,772,156.71 €``, **0 paradoxically accepted blocks (PABs)**, and **0 paradoxically rejected blocks (PRBs)**.

Regenerated Table 1 (Modeled PUN vs. Real Italian PUN)
------------------------------------------------------

Non-block hours (``h1``–``h8``, ``h21``–``h24``) match GME's realized PUN to within ``2.56e-4 €/MWh``; block hours (``h9``–``h20``) consistently reduce the PUN due to the additional block supply.

.. list-table::
   :header-rows: 1
   :widths: 15 28 29 28

   * - Hour
     - PUN Real (€/MWh)
     - PUN With Blocks (€/MWh)
     - Difference (€/MWh)
   * - h1
     - 45.822320
     - 45.822538
     - +0.000218
   * - h2
     - 44.160000
     - 44.160229
     - +0.000229
   * - h3
     - 42.240000
     - 42.240241
     - +0.000241
   * - h4
     - 39.290000
     - 39.290250
     - +0.000250
   * - h5
     - 36.000000
     - 36.000256
     - +0.000256
   * - h6
     - 41.990000
     - 41.990252
     - +0.000252
   * - h7
     - 42.250000
     - 42.250237
     - +0.000237
   * - h8
     - 44.970000
     - 44.970226
     - +0.000226
   * - **h9**
     - **45.000000**
     - **43.230223**
     - **-1.769777**
   * - **h10**
     - **44.940000**
     - **42.270212**
     - **-2.669788**
   * - **h11**
     - **45.024790**
     - **44.643664**
     - **-0.381126**
   * - **h12**
     - **45.709640**
     - **45.561667**
     - **-0.147973**
   * - **h13**
     - **46.700810**
     - **45.394901**
     - **-1.305909**
   * - **h14**
     - **43.980140**
     - **43.643277**
     - **-0.336863**
   * - **h15**
     - **44.961410**
     - **41.893079**
     - **-3.068331**
   * - **h16**
     - **47.532150**
     - **45.170676**
     - **-2.361474**
   * - **h17**
     - **49.906020**
     - **47.999960**
     - **-1.906060**
   * - **h18**
     - **54.300000**
     - **52.609966**
     - **-1.690034**
   * - **h19**
     - **51.910000**
     - **50.329967**
     - **-1.580033**
   * - **h20**
     - **51.380000**
     - **50.070161**
     - **-1.309839**
   * - h21
     - 49.200000
     - 49.199967
     - -0.000033
   * - h22
     - 45.730000
     - 45.730173
     - +0.000173
   * - h23
     - 44.840000
     - 44.840188
     - +0.000188
   * - h24
     - 38.110000
     - 38.110208
     - +0.000208

Regenerated Table 2 (Block Acceptance Ratio & Surplus)
------------------------------------------------------

.. note::

   Because NumPy's legacy RNG stream and Python dictionary iteration order changed between Python 2.7 / NumPy 1 (2018) and Python 3.12 / NumPy 2.5 (2026), ``generate_block_orders.py`` with ``seed=1984`` draws a different 50-block sample from the same distributions (:math:`P^B_p \sim \mathcal{N}(50, 10^2)`, :math:`S^{B,\max}_{tp} \sim \mathcal{U}(1, 75)`). Every ITM block (``Surplus > 0``) is fully cleared (``rp = 1``) and every OTM block (``Surplus < 0``) is rejected (``rp = 0``), with 0 PABs and 0 PRBs.

.. list-table::
   :header-rows: 1
   :widths: 12 22 22 22 22

   * - Block #
     - PUN (``SICI``) :math:`r_p`
     - ``SICI`` Surplus (€)
     - non-PUN (``SVIZ``) :math:`r_p`
     - ``SVIZ`` Surplus (€)
   * - #1
     - 0
     - -1,511.17
     - 0
     - -5,619.86
   * - #2
     - 1
     - 927.64
     - 0
     - -7,623.04
   * - #3
     - 0
     - -2,970.09
     - 1
     - 3,298.28
   * - #4
     - 1
     - 4,614.73
     - 0
     - -3,083.65
   * - #5
     - 1
     - 1,093.08
     - 1
     - 4,374.32
   * - #6
     - 0
     - -3,508.42
     - 1
     - 1,549.60
   * - #7
     - 0
     - -1,867.33
     - 0
     - -150.91
   * - #8
     - 0
     - -4,884.67
     - 0
     - -4,210.96
   * - #9
     - 0
     - -4,975.64
     - 0
     - -568.09
   * - #10
     - 1
     - 223.09
     - 1
     - 6,213.62
   * - #11
     - 1
     - 2,000.00
     - 1
     - 10,637.82
   * - #12
     - 0
     - -2,159.03
     - 0
     - -5,144.09
   * - #13
     - 1
     - 4,521.74
     - 1
     - 2,641.25
   * - #14
     - 0
     - -1,379.21
     - 0
     - -6,025.02
   * - #15
     - 0
     - -3,371.20
     - 1
     - 5,006.85
   * - #16
     - 1
     - 6,892.22
     - 1
     - 2,071.00
   * - #17
     - 1
     - 2,749.43
     - 0
     - -74.33
   * - #18
     - 1
     - 62.08
     - 0
     - -8,221.15
   * - #19
     - 0
     - -5,840.14
     - 0
     - -3,191.25
   * - #20
     - 1
     - 2,428.59
     - 0
     - -4,190.86
   * - #21
     - 1
     - 61.39
     - 0
     - -4,799.20
   * - #22
     - 0
     - -755.18
     - 0
     - -804.98
   * - #23
     - 0
     - -560.80
     - 1
     - 630.05
   * - #24
     - 0
     - -4,866.52
     - 1
     - 473.60
   * - #25
     - 1
     - 130.12
     - 0
     - -7,359.59
