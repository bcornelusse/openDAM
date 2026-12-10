import math
import os

import pyomo.environ  # noqa: F401 - registers Pyomo solver plugins
from pyomo.opt import SolverFactory, TerminationCondition

## Verbose mode.
VERBOSE = True

## It accounts for market split
#  in creating ATM constraints
SPLIT = True

## additional set of options
#  useful for blocks
SECONDARY_SET = True

## exponent in the binary espansion
BINARY_EXP_NUMBER = 19

## Debug mode.
DEBUG = True
LOG_FOLDER = '../debug'

## Solver.
SOLVER_NAME = os.environ.get("OPENDAM_SOLVER", "gurobi")
SOLVER = None


def configure_solver(solver_name=None):
    """Instantiate and configure the module-level Pyomo solver."""
    global SOLVER_NAME, SOLVER

    if solver_name is not None:
        SOLVER_NAME = solver_name

    name = SOLVER_NAME.lower()
    if name == 'gurobi':
        solver = SolverFactory('gurobi_direct')
        if solver is None or not solver.available(exception_flag=False):
            solver = SolverFactory('gurobi')
        if solver is None or not solver.available(exception_flag=False):
            raise RuntimeError('Unable to instantiate the Gurobi solver.')

        solver.options["TimeLimit"] = 1500
        solver.options["MIPGap"] = 1e-6
        solver.options["MIPFocus"] = 1
        solver.options["IntFeasTol"] = 1e-9
        solver.options["OptimalityTol"] = 1e-9
        solver.options["FeasibilityTol"] = 1e-9
    elif name == 'cplex':
        solver = SolverFactory('cplex')
        if solver is None:
            raise RuntimeError('Unable to instantiate the CPLEX solver.')

        # Local Cplex. Options in interactive format.
        solver.options["timelimit"] = 1500
        solver.options["mip tolerances mipgap"] = 1e-6
        solver.options["emphasis mip"] = 1

        solver.options["mip tolerances integrality"] = 0
        solver.options["simplex tolerances optimality"] = 1e-9
        solver.options["simplex tolerances feasibility"] = 1e-9

        solver.options["mip strategy startalgorithm"] = 1
        solver.options["mip cuts mircut"] = 2
        solver.options["mip cuts flowcovers"] = 2

        if SECONDARY_SET:
            solver.options["simplex crash"] = 0
            solver.options["lpmethod"] = 1
            solver.options["mip cuts cliques"] = 3
    else:
        solver = SolverFactory(SOLVER_NAME)
        if solver is None:
            raise RuntimeError(f'Unable to instantiate the solver {SOLVER_NAME!r}.')

    SOLVER_NAME = name
    SOLVER = solver
    return solver


def set_tolerances(optimality=None, feasibility=None):
    """Set optimality and feasibility tolerances on the configured solver."""
    if SOLVER is None:
        return
    if SOLVER_NAME == 'gurobi':
        if optimality is not None:
            SOLVER.options["OptimalityTol"] = optimality
        if feasibility is not None:
            SOLVER.options["FeasibilityTol"] = feasibility
    elif SOLVER_NAME == 'cplex':
        if optimality is not None:
            SOLVER.options["simplex tolerances optimality"] = optimality
        if feasibility is not None:
            SOLVER.options["simplex tolerances feasibility"] = feasibility


def get_feasibility_tolerance():
    """Return the current feasibility tolerance configured on the solver."""
    if SOLVER is None:
        return None
    if SOLVER_NAME == 'gurobi':
        return SOLVER.options.get("FeasibilityTol")
    if SOLVER_NAME == 'cplex':
        return SOLVER.options.get("simplex tolerances feasibility")
    return None


def get_optimality_tolerance():
    """Return the current optimality tolerance configured on the solver."""
    if SOLVER is None:
        return None
    if SOLVER_NAME == 'gurobi':
        return SOLVER.options.get("OptimalityTol")
    if SOLVER_NAME == 'cplex':
        return SOLVER.options.get("simplex tolerances optimality")
    return None


def set_threads(threads):
    """Set or clear the thread limit on the configured solver."""
    if SOLVER is None:
        return
    if SOLVER_NAME == 'gurobi':
        if threads is not None:
            SOLVER.options["Threads"] = int(threads)
        else:
            SOLVER.options.pop("Threads", None)
    elif SOLVER_NAME == 'cplex':
        if threads is not None:
            SOLVER.options["threads"] = int(threads)
        else:
            SOLVER.options.pop("threads", None)


def set_mip_gap(gap):
    """Set the relative MIP optimality gap tolerance on the configured solver."""
    if SOLVER is None:
        return
    if SOLVER_NAME == 'gurobi':
        SOLVER.options["MIPGap"] = gap
    elif SOLVER_NAME == 'cplex':
        SOLVER.options["mip tolerances mipgap"] = gap


def get_mip_gap():
    """Return the current relative MIP optimality gap tolerance."""
    if SOLVER is None:
        return None
    if SOLVER_NAME == 'gurobi':
        return SOLVER.options.get("MIPGap")
    if SOLVER_NAME == 'cplex':
        return SOLVER.options.get("mip tolerances mipgap")
    return None


def set_cutoff(cutoff):
    """Set or clear the objective cutoff on the configured solver."""
    if SOLVER is None:
        return
    if SOLVER_NAME == 'gurobi':
        if cutoff is not None:
            SOLVER.options["Cutoff"] = cutoff
        else:
            SOLVER.options.pop("Cutoff", None)


def has_solution(results):
    """Return True if a Pyomo solve result indicates an available primal solution."""
    if results is None:
        return False
    tc = getattr(results.solver, "termination_condition", None)
    if tc in {
        TerminationCondition.optimal,
        TerminationCondition.feasible,
        TerminationCondition.locallyOptimal,
        TerminationCondition.globallyOptimal,
    }:
        return True
    if tc in {TerminationCondition.maxTimeLimit, TerminationCondition.maxIterations}:
        solutions = getattr(results, "solution", None)
        return solutions is not None and len(solutions) > 0
    return False


def get_absolute_gap(results):
    """Safely compute the absolute MIP gap from Pyomo solver results."""
    if results is None:
        return float('nan')
    try:
        problem = results.problem[0] if len(results.problem) > 0 else results.problem
        ub = getattr(problem, "upper_bound", None)
        lb = getattr(problem, "lower_bound", None)
        if ub is not None and lb is not None and math.isfinite(ub) and math.isfinite(lb):
            return abs(ub - lb)
    except (IndexError, KeyError, TypeError, AttributeError):
        pass
    tc = getattr(results.solver, "termination_condition", None)
    if tc in {TerminationCondition.optimal, TerminationCondition.globallyOptimal}:
        return 0.0
    return float('nan')


if os.environ.get("OPENDAM_DOCS_BUILD") != "1" and os.environ.get("READTHEDOCS") != "True":
    configure_solver(SOLVER_NAME)

## Numerical accuracy.
EPS = 1e-4

# Network
NO_EXCHANGE_CAPACITY = False

## options for PUN_DAM
PUN_IMBALACE_TOL_LB = -1
PUN_IMBALACE_TOL_UB = 5

## options for COMPLEX_DAM

# General
PRIMAL = True
DUAL = True

# Specific to complex
APPLY_LOAD_GRADIENT = True
APPLY_SCHEDULED_STOP = True
APPLY_MIC = True and PRIMAL and DUAL
