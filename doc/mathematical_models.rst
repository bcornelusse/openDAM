===================
Mathematical Models
===================

This section summarizes the mathematical formulations implemented in :mod:`openDAM.model.pun_dam_model` and :mod:`openDAM.model.complex_order_model` and maps paper notation to Pyomo model components.

PUN + Curtailable Block Orders (``PUN_DAM``)
============================================

The formulation implemented in :mod:`openDAM.model.pun_dam_model` follows:

   Savelli, I., Cornélusse, B., Giannitrapani, A., Paoletti, S., & Vicino, A. (2018). A new approach to electricity market clearing with uniform purchase price and curtailable block orders. *Applied Energy*, 226, 618–630. `https://doi.org/10.1016/j.apenergy.2018.06.003 <https://doi.org/10.1016/j.apenergy.2018.06.003>`__

Bilevel Structure and Single-Level MILP
---------------------------------------

Under the Italian Uniform Purchase Price (PUN / UPP) scheme, all UPP consumers pay a single clearing price :math:`\pi_t` across UPP zones :math:`\mathcal{Z}^\pi`, while producers (and non-UPP consumers, such as pumping units and foreign zones :math:`\mathcal{Z}^\zeta`) are cleared at zonal prices :math:`\zeta_{ti}`:

.. math::

   \pi_t \sum_{k \in \mathcal{K}^\pi_t} d^\pi_{tk} = \sum_{i \in \mathcal{Z}^\pi} \sum_{k \in \mathcal{K}^\pi_{ti}} \zeta_{ti} d^\pi_{tk} + \kappa_t, \qquad \kappa_t \in [-1, 5], \quad \forall t \in \mathcal{T}.

Because :math:`\zeta_{ti}` are the dual variables of the lower-level hourly power-balance constraints, the market clearing problem with curtailable profile block orders (:math:`R^{\min}_p \le r_p \le 1` when :math:`u^B_p = 1`) forms a non-linear integer bilevel program:

1. **Upper level**: determines the UPP :math:`\pi_t`, PUN order moneyness binaries (:math:`u^g_{tk}` strictly in-the-money, :math:`u^e_{tk}` at-the-money, :math:`u^w_{tk}` welfare-dispatched ATM, :math:`u^d_{tk}` dispatch-only ATM), merit-order precedence, block order moneyness (:math:`u^B_p = 1` implies non-negative block surplus, forbidding paradoxically accepted blocks while allowing paradoxically rejected blocks), and the PUN definition with tolerance :math:`\kappa_t`.
2. **Lower level**: for fixed upper-level decisions, solves a continuous linear social-welfare maximization problem clearing non-UPP demand :math:`d^\zeta_{tk}`, supply :math:`s_{tp}`, block ratios :math:`r_p`, inter-zonal flows :math:`f_{tij}`, and welfare-dispatched ATM PUN quantities :math:`d^w_{tk}`.
3. **Single-level MILP**: replaces the lower-level LP by its primal feasibility, dual feasibility, and **strong duality** equality, eliminating all bilinear products of binary and continuous variables via McCormick big-:math:`M` constraints and handling the remaining bilinear product :math:`\zeta_{ti} \sum_{k \in \mathcal{K}^\pi_{ti}} d^d_{tk}` via an exact binary expansion with :math:`J = \text{BINARY\_EXP\_NUMBER} = 19` bits scaled by :math:`10^{-3}` (matching GME's 3-decimal MWh precision):

.. math::

   10^{-3} \sum_{j=0}^{18} 2^j b_{tji} = \sum_{k \in \mathcal{K}^\pi_{ti}} d^d_{tk} \qquad \forall t \in \mathcal{T}, \; i \in \mathcal{Z}^\pi.

Symbol-to-Code Mapping (``pun_dam_model.py``)
---------------------------------------------

.. list-table::
   :header-rows: 1
   :widths: 22 24 54

   * - Paper Symbol
     - Pyomo Component
     - Meaning in ``PUN_DAM.create_model``
   * - :math:`\pi_t`
     - ``model.pi[t]``
     - Uniform Purchase Price (PUN) in period ``t``
   * - :math:`\zeta_{ti}`
     - ``model.pZi[l, t]``
     - Zonal price (dual of ``model.p_balance``)
   * - :math:`\kappa_t`
     - ``model.imbalance[t]``
     - UPP balance error tolerance bounded by ``[PUN_IMBALACE_TOL_LB, PUN_IMBALACE_TOL_UB]`` (``[-1, 5]``)
   * - :math:`d^\zeta_{tk}, s_{tp}`
     - ``model.dk[b], model.sp[b]``
     - Cleared non-UPP demand and simple supply volumes
   * - :math:`d^\pi_{tk}, d^w_{tk}, d^d_{tk}`
     - ``model.dkpi[b], model.dwk[b], model.ddk[b]``
     - Total, welfare-dispatched ATM, and economic-dispatch ATM PUN volumes
   * - :math:`u^g_{tk}, u^e_{tk}, u^w_{tk}, u^d_{tk}`
     - ``model.ugk[b], model.uek[b], model.uwk[b], model.udk[b]``
     - PUN ITM, ATM, ATM-welfare, and ATM-dispatch binary indicators
   * - :math:`b_{tji}`
     - ``model.bexp[t, j, l]``
     - Binary expansion bits in ``model.p_binary_expansion``
   * - :math:`r_p, u^B_p`
     - ``model.rp[b], model.ubp[b]``
     - Block acceptance ratio and binary acceptance indicator
   * - :math:`f_{tij}, u^f_{tij}`
     - ``model.f[i, j, t], model.uf[i, j, t]``
     - Inter-zonal flow and loose market-split congestion indicator
   * - :math:`\varphi^\zeta_{tk}, \varphi^w_{tk}, \varphi^s_{tp}`
     - ``model.vphiknonPUNw, model.vphikPUNw, model.vphip``
     - Lower-level dual variables for demand and supply capacity constraints
   * - :math:`\delta^{\max}_{tij}, \eta_{tij}`
     - ``model.deltaMax, model.etaij``
     - Dual variables for flow capacity and skew-symmetry constraints
   * - :math:`\varphi^{B,\max}_p, \varphi^{B,\min}_p`
     - ``model.vphibMax, model.vphibMin``
     - Dual variables for block MAR bounds
   * - :math:`y^{g\pi}, y^{g\zeta}, y^{w\varphi}, y^{b\zeta}, y^{B\varphi,\max}, y^{B\varphi,\min}`
     - ``yugPUNk, yugPzk, yuwvphik, ybPzi, ypMax, ypMin``
     - Auxiliary continuous variables linearizing binary :math:`\times` continuous products

Market-Split ATM Merit Order and Advanced Solution Method
---------------------------------------------------------

* **Market-split detection (``options.SPLIT = True``)**: For equal-price PUN orders across different UPP zones (including multi-hop paths up to 4 intermediate zones in ``model.LpunExt``), ``ATM_split_order_*`` constraints enforce merit-order execution whenever no line on the path has ``model.uf[i, j, t] == 1``. ``p_uf_def`` implements the loose inequality (Eq. 52 of the paper) ``uf[i, j, p] <= (f[i, j, p] + flow_max[j, i, p]) / (flow_max[i, j, p] + flow_max[j, i, p])``.
* **Fixed price-cap orders**: Demand orders submitted at ``MAX_PRICE`` (3000 EUR/MWh) are pre-fixed via ``fix_window()`` as in-the-money (``ugk = 1``), reducing the effective binary variable count from ``nbinvar_initial`` to ``nbinvar``.
* **Advanced Solution Method (``PUN_DAM.advanced_solve``)**:

  1. **Phase 1**: Solve a PUN-relaxed LP (``relax_PUN=True``) and compute a volume-weighted average zonal price :math:`\bar{\pi}_t` per period. (If Phase 1 is infeasible on a particular instance, ``advanced_solve`` logs a warning and falls back directly to ``simple_solve``.)
  2. **Phase 2**: Call ``fix_window()`` with restricted bounds :math:`[\bar{\pi}_t - 1, \bar{\pi}_t + 1]` €/MWh and solve the reduced MILP to obtain a high-quality primal feasible incumbent.
  3. **Phase 3**: Unfix the restricted window via ``fix_window(model)`` while retaining the Phase 2 variable values as a Gurobi MIP start (``warmstart=True``), and solve the full MILP to proven optimality.

Complex Orders (``COMPLEX_DAM``)
================================

:class:`~openDAM.model.complex_order_model.COMPLEX_DAM` models European day-ahead clearing with block bids and Iberian-style complex orders using a single-level primal-dual MILP:

* **Primal constraints**: energy balance per zone and period (``model.balance``), sub-order deactivation when complex order binary ``model.xc[o] = 0`` (except first-step scheduled-stop bids within ``SSperiods``), and upward/downward load-gradient ramping limits (``complex_lg_up``, ``complex_lg_down``) across consecutive periods.
* **Dual constraints & ramping adjustment**: dual feasibility for plain single-period bids (``sBidSurplus``), complex sub-orders including the ramping shadow-price adjustment ``model.pi_lg[o, p]`` (``complex_sBidSurplus``, ``LG_price_def``), block bids (``bBidSurplus``), and transmission capacities (``dualCapacity``).
* **Minimum Income Condition (``cMIC``)**: requires total complex order income (surplus ``model.sc[o]`` plus variable cost recovery) to exceed ``FT + VT * accepted_volume`` whenever ``model.xc[o] = 1``.
* **Strong duality (``primalEqualsDual``)**: enforces primal social welfare :math:`\ge` dual objective, with a tiny tie-breaking term ``1e-5 * xc[i]`` in ``primalDualObj`` to favor accepting indifferent complex orders.
* **Paradoxically rejected detection (``getPRcomplexOrders``)**: after solving, rejected complex orders (``acceptance < EPS``) are evaluated against clearing prices to flag paradoxically rejected orders (``isPR``).
