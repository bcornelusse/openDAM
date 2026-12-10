#!/usr/bin/env python3
"""Reproduce the Italian day-ahead market (MGP) experiments from Savelli et al. (2018).

Sections supported:
  - 5.3: January 1, 2018 full-day clearing with 50 curtailable profile block orders
         (Tables 1 and 2).
  - 5.2: January 1-31, 2018 hourly PUN clearing (744 hourly problems, Figure 7).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import logging
import os
import sqlite3
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import openDAM.conf.options as options
from openDAM.dataio import dam_db_loader
from openDAM.dataio.GME_xml_importer import GMEImporter
from openDAM.dataio.create_dam_db_from_csv import create_tables
from openDAM.dataio.generate_block_orders import generate_blocks_for_db


JAN_DATES = [f"201801{d:02d}" for d in range(1, 32)]

# Worker-process globals for Section 5.2 parallel execution
_WORKER_LOADER = None
_WORKER_CONN = None


def _build_daily_db(data_dir: Path, db_path: Path, date_str: str = "20180101") -> None:
    if db_path.exists():
        conn = sqlite3.connect(db_path)
        try:
            days = {r[0] for r in conn.execute("SELECT DAY_ID FROM DAYS").fetchall()}
            if int(date_str) in days:
                return
        except sqlite3.Error:
            pass
        finally:
            conn.close()
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    try:
        create_tables(conn)
        importer = GMEImporter(str(data_dir), date_str)
        importer.to_sql(conn, split_by_period=False)
    finally:
        conn.close()


def _build_split_db(data_dir: Path, db_path: Path, dates: list[str]) -> None:
    expected_days = {int(d) * 100 + h for d in dates for h in range(1, 25)}
    if db_path.exists():
        conn = sqlite3.connect(db_path)
        try:
            days = {r[0] for r in conn.execute("SELECT DAY_ID FROM DAYS").fetchall()}
            if expected_days.issubset(days):
                print(f"Using existing split DB at {db_path} ({len(days)} hourly problems)")
                return
        except sqlite3.Error:
            pass
        finally:
            conn.close()
        db_path.unlink()

    print(f"Importing {len(dates)} days (split by hour) into {db_path}...")
    t0 = time.time()
    conn = sqlite3.connect(db_path)
    try:
        create_tables(conn)
        for idx, date_str in enumerate(dates, 1):
            print(f"  [{idx}/{len(dates)}] Importing {date_str}...")
            importer = GMEImporter(str(data_dir), date_str)
            importer.to_sql(conn, split_by_period=True)
        # Speed up hourly lookups for 744 solves
        for tbl in ("DAYS", "ZONES", "LINES", "LINE_DATA", "PUNORDERS", "CURVES", "CURVE_DATA", "BLOCKS", "BLOCK_DATA"):
            conn.execute(f"CREATE INDEX IF NOT EXISTS idx_{tbl}_day ON {tbl}(DAY_ID)")
        conn.commit()
    finally:
        conn.close()
    print(f"Finished importing {len(dates)} days in {time.time() - t0:.1f}s")


def run_section_53(data_dir: Path, out_dir: Path, seed: int = 1984) -> None:
    print("\n=== Running Section 5.3: 2018-01-01 + 50 curtailable block orders ===")
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "gme_20180101_daily.sqlite3"
    _build_daily_db(data_dir, db_path, "20180101")
    generate_blocks_for_db(str(db_path), from_date=20180101, to_date=20180101, seed=seed)

    options.configure_solver("gurobi")
    options.set_threads(None)  # Let Gurobi use available cores for single 24h MILP
    options.SOLVER.options["LogToConsole"] = 1

    loader = dam_db_loader.Loader(str(data_dir), db_path.name)
    try:
        dam = loader.read_day(20180101)
        t_build0 = time.time()
        dam.create_model()
        t_build = time.time() - t_build0
        print(
            f"Model built in {t_build:.2f}s: "
            f"{len(dam.model.punBids)} PUN, {len(dam.model.demandBids)} non-PUN demand, "
            f"{len(dam.model.supplyBids)} supply, {len(dam.model.bBids)} blocks, "
            f"{dam.nbinvar} binary vars (initial {dam.nbinvar_initial})"
        )
        dam.solve(VERBOSE=True, strategy="Advanced")

        # Real PUN prices from SQLite
        conn = sqlite3.connect(db_path)
        try:
            real_df = pd.read_sql_query(
                "SELECT Period, PUN FROM REAL_PRICES WHERE DAY_ID = '20180101' ORDER BY Period",
                conn,
            )
        finally:
            conn.close()

        real_pun = {int(r["Period"]): float(r["PUN"]) for _, r in real_df.iterrows()}
        modeled_pun = dam.prices(0)

        t1_rows = []
        for h in range(1, 25):
            pr = real_pun[h]
            pm = float(modeled_pun[h])
            t1_rows.append(
                {
                    "Hour": f"h{h}",
                    "Period": h,
                    "PUN_Real": pr,
                    "PUN_With_Blocks": pm,
                    "Difference": pm - pr,
                    "Block_Hour": 9 <= h <= 20,
                }
            )
        t1_df = pd.DataFrame(t1_rows)
        t1_df.to_csv(out_dir / "table1_pun_blocks.csv", index=False)

        # Table 2: Block orders acceptance & surplus
        t2_rows = []
        zone_local_idx = {}
        for b in dam.block_orders:
            zname = dam.zones[b.location].name
            zone_local_idx[zname] = zone_local_idx.get(zname, 0) + 1
            zonal_prices = dam.prices(b.location)
            surplus = sum(zonal_prices[t] * v for t, v in b.volumes.items()) - b.price * b.total_volume()
            t2_rows.append(
                {
                    "Zone": zname,
                    "Zone_Group": "PUN" if zname == "SICI" else "non-PUN",
                    "Block_Order": zone_local_idx[zname],
                    "Block_ID": b.id,
                    "Submitted_Price": b.price,
                    "Total_Volume": b.total_volume(),
                    "rp": float(b.acceptance),
                    "Surplus": float(surplus),
                }
            )
        t2_df = pd.DataFrame(t2_rows)
        t2_df.to_csv(out_dir / "table2_blocks.csv", index=False)

        pab_count = int(((t2_df["rp"] > 1e-4) & (t2_df["Surplus"] < -1e-4)).sum())
        prb_count = int(((t2_df["rp"] < 1.0 - 1e-4) & (t2_df["Surplus"] > 1e-4)).sum())
        atm_df = t2_df[(t2_df["Surplus"].abs() <= 1e-3) & (t2_df["rp"] > 1e-4) & (t2_df["rp"] < 1.0 - 1e-4)]
        non_block_diff = t1_df.loc[~t1_df["Block_Hour"], "Difference"].abs().max()

        summary = {
            "date": "20180101",
            "seed": seed,
            "t_build_s": round(t_build, 3),
            "t_solve_s": round(float(dam.t_solve), 3),
            "pun_orders": int(len(dam.model.punBids)),
            "non_pun_demand_orders": int(len(dam.model.demandBids)),
            "supply_orders": int(len(dam.model.supplyBids)),
            "block_orders": int(len(dam.model.bBids)),
            "nbinvar": int(dam.nbinvar),
            "nbinvar_initial": int(dam.nbinvar_initial),
            "expansion": bool(dam.expansion),
            "welfare": float(dam.welfare),
            "absolute_gap": float(dam.absolute_gap),
            "pab_count": pab_count,
            "prb_count": prb_count,
            "atm_partial_blocks": atm_df[["Zone", "Block_Order", "rp", "Surplus"]].to_dict(orient="records"),
            "max_abs_diff_non_block_hours": float(non_block_diff),
        }
        (out_dir / "section53_summary.json").write_text(json.dumps(summary, indent=2))
        print("Section 5.3 summary:", json.dumps(summary, indent=2))
    finally:
        loader.close()


def _init_section52_worker(data_dir_str: str, db_name: str, threads: int) -> None:
    global _WORKER_LOADER, _WORKER_CONN
    logging.getLogger().setLevel(logging.WARNING)
    options.configure_solver("gurobi")
    options.set_threads(threads)
    options.SOLVER.options["LogToConsole"] = 0
    _WORKER_LOADER = dam_db_loader.Loader(data_dir_str, db_name)
    _WORKER_CONN = sqlite3.connect(os.path.join(data_dir_str, db_name))


def _solve_single_hour(day_id: int) -> dict:
    date_str = str(day_id // 100)
    hour = day_id % 100
    try:
        # Reset default tight tolerances per hour (simple_solve / advanced_solve relax to 1e-6 if needed)
        options.set_tolerances(optimality=1e-9, feasibility=1e-9)
        dam = _WORKER_LOADER.read_day(day_id)
        dam.create_model()
        dam.solve(VERBOSE=False, strategy="Advanced")

        pun_model = float(dam.prices(0)[1])

        row = _WORKER_CONN.execute(
            "SELECT PUN FROM REAL_PRICES WHERE DAY_ID = ? AND Period = ?",
            (date_str, hour),
        ).fetchone()
        pun_real = float(row[0]) if row is not None else float("nan")

        awarded_rows = _WORKER_CONN.execute(
            "SELECT PUN_ID, AWARDED_QUANTITY FROM AWARDED_PUN WHERE DAY_ID = ? AND PERIOD = ?",
            (date_str, hour),
        ).fetchall()
        awarded_map = {int(pid): float(qty) for pid, qty in awarded_rows}

        max_qty_diff = 0.0
        for po in dam.punOrders:
            cleared_qty = float(po.acceptance) * float(po.volume)
            ref_qty = awarded_map.get(int(po.id), 0.0)
            diff = abs(cleared_qty - ref_qty)
            if diff > max_qty_diff:
                max_qty_diff = diff

        return {
            "day_id": day_id,
            "date": date_str,
            "hour": hour,
            "nbinvar": int(dam.nbinvar),
            "nbinvar_initial": int(dam.nbinvar_initial),
            "t_solve": float(dam.t_solve),
            "expansion": bool(dam.expansion),
            "welfare": float(dam.welfare),
            "absolute_gap": float(dam.absolute_gap),
            "pun_model": pun_model,
            "pun_real": pun_real,
            "pun_diff": pun_model - pun_real,
            "max_pun_qty_diff": max_qty_diff,
            "pun_orders": int(len(dam.model.punBids)),
            "demand_orders": int(len(dam.model.demandBids)),
            "supply_orders": int(len(dam.model.supplyBids)),
            "status": "ok",
        }
    except Exception as exc:
        return {
            "day_id": day_id,
            "date": date_str,
            "hour": hour,
            "nbinvar": 0,
            "nbinvar_initial": 0,
            "t_solve": float("nan"),
            "expansion": False,
            "welfare": float("nan"),
            "absolute_gap": float("nan"),
            "pun_model": float("nan"),
            "pun_real": float("nan"),
            "pun_diff": float("nan"),
            "max_pun_qty_diff": float("nan"),
            "pun_orders": 0,
            "demand_orders": 0,
            "supply_orders": 0,
            "status": f"error: {exc}",
        }


def _plot_figure7(hourly_df: pd.DataFrame, out_path: Path) -> None:
    df = hourly_df.sort_values("day_id").reset_index(drop=True)
    x = np.arange(len(df))

    fig, ax1 = plt.subplots(figsize=(10.5, 4.5), dpi=150)

    bars = ax1.bar(x, df["nbinvar"], width=1.0, color="#00AEEF", alpha=0.85, label="Binary Variables")
    ax1.set_xlabel("Hourly Problem, January 1st to 31st")
    ax1.set_ylabel("Number of Binary Variables")
    ax1.set_xlim(-0.5, len(df) - 0.5)
    ax1.set_ylim(0, max(1500, float(df["nbinvar"].max()) * 1.1))

    tick_positions = [0, 6 * 24, 13 * 24, 20 * 24, 27 * 24]
    tick_labels = ["1st", "7th", "14th", "21st", "28th"]
    ax1.set_xticks(tick_positions)
    ax1.set_xticklabels(tick_labels)

    ax2 = ax1.twinx()
    line = ax2.plot(x, df["t_solve"], color="#E62E2D", linewidth=1.1, label="Gurobi Time")
    ax2.set_ylabel("Gurobi Time (seconds)")
    max_t = float(df["t_solve"].max()) if df["t_solve"].notna().any() else 10.0
    ax2.set_ylim(0, max(5.0, max_t * 1.15))

    handles = [bars, line[0]]
    labels = [h.get_label() for h in handles]
    ax1.legend(handles, labels, loc="upper left", frameon=True)

    plt.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def run_section_52(
    data_dir: Path, out_dir: Path, workers: int = 6, threads: int = 2, retry_failed: bool = False
) -> None:
    print(f"\n=== Running Section 5.2: 744 hourly problems (workers={workers}, threads={threads}) ===")
    out_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "gme_201801_split.sqlite3"
    _build_split_db(data_dir, db_path, JAN_DATES)

    hourly_csv = out_dir / "section52_hourly.csv"
    existing_by_id = {}
    if retry_failed and hourly_csv.exists():
        prev_df = pd.read_csv(hourly_csv)
        for row in prev_df.to_dict(orient="records"):
            if row.get("status") == "ok":
                existing_by_id[int(row["day_id"])] = row

    all_day_ids = [int(d) * 100 + h for d in JAN_DATES for h in range(1, 25)]
    day_ids = [did for did in all_day_ids if did not in existing_by_id]
    if existing_by_id:
        print(f"Reusing {len(existing_by_id)} solved hours; running {len(day_ids)} remaining hours")

    t0 = time.time()
    results = list(existing_by_id.values())
    if day_ids:
        with concurrent.futures.ProcessPoolExecutor(
            max_workers=workers,
            initializer=_init_section52_worker,
            initargs=(str(data_dir), db_path.name, threads),
        ) as executor:
            for idx, res in enumerate(executor.map(_solve_single_hour, day_ids, chunksize=4), 1):
                results.append(res)
                if idx % 72 == 0 or idx == len(day_ids) or res["status"] != "ok":
                    print(
                        f"  [{idx}/{len(day_ids)}] {res['day_id']} status={res['status']} "
                        f"nbin={res['nbinvar']} t={res['t_solve']:.2f}s "
                        f"pun_diff={res['pun_diff']:+.6f} qty_diff={res['max_pun_qty_diff']:.4f}"
                    )

    wall_time = time.time() - t0
    df = pd.DataFrame(results).sort_values("day_id").reset_index(drop=True)
    df.to_csv(hourly_csv, index=False)

    ok_df = df[df["status"] == "ok"]
    total_orders = int((ok_df["pun_orders"] + ok_df["demand_orders"] + ok_df["supply_orders"]).sum())
    expansion_count = int(ok_df["expansion"].sum())

    summary = {
        "total_hours": int(len(df)),
        "solved_ok": int(len(ok_df)),
        "failed": int(len(df) - len(ok_df)),
        "total_orders": total_orders,
        "avg_nbinvar": round(float(ok_df["nbinvar"].mean()), 2),
        "max_nbinvar": int(ok_df["nbinvar"].max()),
        "avg_solve_time_s": round(float(ok_df["t_solve"].mean()), 3),
        "max_solve_time_s": round(float(ok_df["t_solve"].max()), 3),
        "max_solve_time_day_id": int(ok_df.loc[ok_df["t_solve"].idxmax(), "day_id"]),
        "sum_solve_time_s": round(float(ok_df["t_solve"].sum()), 2),
        "wall_time_s": round(wall_time, 2),
        "expansion_count": expansion_count,
        "expansion_pct": round(100.0 * expansion_count / max(1, len(ok_df)), 2),
        "expansion_day_ids": [int(x) for x in ok_df.loc[ok_df["expansion"], "day_id"].tolist()],
        "max_abs_pun_diff": float(ok_df["pun_diff"].abs().max()),
        "max_pun_qty_diff": float(ok_df["max_pun_qty_diff"].max()),
        "hours_with_qty_mismatch_gt_1e-2": int((ok_df["max_pun_qty_diff"] > 1e-2).sum()),
    }
    (out_dir / "section52_summary.json").write_text(json.dumps(summary, indent=2))
    _plot_figure7(df, out_dir / "figure7.png")
    print("Section 5.2 summary:", json.dumps(summary, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Reproduce Italian MGP experiments from Savelli et al. (2018)")
    parser.add_argument("--section", choices=["5.2", "5.3", "both"], default="both")
    parser.add_argument("--data-dir", type=Path, default=Path("data/gme_201801"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/paper_results"))
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--seed", type=int, default=1984)
    parser.add_argument("--retry-failed", action="store_true", help="Reuse solved hours in section52_hourly.csv and retry failed hours only")
    args = parser.parse_args()

    if args.section in ("5.3", "both"):
        run_section_53(args.data_dir, args.out_dir, seed=args.seed)
    if args.section in ("5.2", "both"):
        run_section_52(args.data_dir, args.out_dir, workers=args.workers, threads=args.threads, retry_failed=args.retry_failed)


if __name__ == "__main__":
    main()
