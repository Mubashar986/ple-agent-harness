import csv
import json
import math
import os
import sys
import time
from collections import deque

import numpy as np
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, milp


TOTAL_TIME_BUDGET_SECONDS = 60.0


def parse_tsplib_euc2d(filepath):
    if not os.path.isfile(filepath):
        raise ValueError(f"Input file does not exist: {filepath}")

    dimension = None
    saw_coord_section = False
    saw_eof = False
    nodes = []
    seen_ids = set()

    with open(filepath, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue

            upper_line = line.upper()
            if not saw_coord_section:
                if upper_line == "EOF":
                    raise ValueError("Unexpected EOF before NODE_COORD_SECTION")

                if ":" in line:
                    key, val = line.split(":", 1)
                else:
                    parts = line.split(None, 1)
                    key = parts[0]
                    val = parts[1] if len(parts) > 1 else ""

                key = key.strip().upper()
                val = val.strip()

                if key == "NODE_COORD_SECTION":
                    saw_coord_section = True
                elif key == "DIMENSION":
                    try:
                        dimension = int(val)
                    except ValueError as exc:
                        raise ValueError(f"Invalid DIMENSION value: {val}") from exc
                elif key == "TYPE":
                    if val.upper() != "TSP":
                        raise ValueError(f"Unsupported TSPLIB TYPE: {val}")
                elif key == "EDGE_WEIGHT_TYPE":
                    if val.upper() != "EUC_2D":
                        raise ValueError(f"Unsupported EDGE_WEIGHT_TYPE: {val}")
            else:
                if upper_line == "EOF":
                    saw_eof = True
                    break

                parts = line.split()
                if len(parts) != 3:
                    raise ValueError(f"Invalid coordinate line: {line}")
                try:
                    node_id = int(parts[0])
                    x = float(parts[1])
                    y = float(parts[2])
                except ValueError as exc:
                    raise ValueError(f"Non-numeric node entry: {line}") from exc

                if not (math.isfinite(x) and math.isfinite(y)):
                    raise ValueError(f"Non-finite coordinates in line: {line}")

                if node_id in seen_ids:
                    raise ValueError(f"Duplicate node identifier: {node_id}")
                seen_ids.add(node_id)
                nodes.append((node_id, x, y))

    if dimension is None:
        raise ValueError("Missing DIMENSION header")
    if dimension < 3:
        raise ValueError(f"DIMENSION must be at least 3 for TSP, got {dimension}")
    if not saw_coord_section:
        raise ValueError("Missing NODE_COORD_SECTION")
    # Official dj38 uses physical end-of-file, not an explicit EOF sentinel.
    # The exact DIMENSION and valid unique records remain mandatory.
    if len(nodes) != dimension:
        raise ValueError(
            f"Node count ({len(nodes)}) does not match DIMENSION ({dimension})"
        )

    nodes.sort(key=lambda item: item[0])
    node_ids = [item[0] for item in nodes]
    coords = np.array([(item[1], item[2]) for item in nodes], dtype=np.float64)
    return node_ids, coords


def compute_distance_matrix(coords):
    dx = coords[:, 0:1] - coords[None, :, 0]
    dy = coords[:, 1:2] - coords[None, :, 1]
    dist = np.sqrt(dx * dx + dy * dy)
    cost_matrix = np.floor(dist + 0.5).astype(np.int64)
    np.fill_diagonal(cost_matrix, 0)
    return cost_matrix


def compute_nearest_neighbor_baseline(node_ids, cost_matrix):
    n = len(node_ids)
    visited = np.zeros(n, dtype=bool)
    current = 0
    visited[current] = True
    rows = []
    total_cost = 0

    for step in range(1, n):
        best_next = -1
        best_cost = None
        for candidate in range(n):
            if visited[candidate]:
                continue
            c = int(cost_matrix[current, candidate])
            if best_cost is None or c < best_cost:
                best_cost = c
                best_next = candidate
        visited[best_next] = True
        rows.append((step, node_ids[current], node_ids[best_next], best_cost))
        total_cost += best_cost
        current = best_next

    closing_cost = int(cost_matrix[current, 0])
    rows.append((n, node_ids[current], node_ids[0], closing_cost))
    total_cost += closing_cost
    return rows, total_cost


def find_connected_components(n, adj):
    visited = [False] * n
    components = []
    for start in range(n):
        if visited[start]:
            continue
        comp = []
        queue = deque([start])
        visited[start] = True
        while queue:
            u = queue.popleft()
            comp.append(u)
            for v in adj[u]:
                if not visited[v]:
                    visited[v] = True
                    queue.append(v)
        components.append(comp)
    return components


def extract_tour_rows(node_ids, cost_matrix, adj):
    n = len(node_ids)
    start = 0
    neighbors = sorted(adj[start])
    if len(neighbors) != 2:
        raise ValueError("Invalid degree at start node")

    prev = start
    curr = neighbors[0]
    rows = [(1, node_ids[start], node_ids[curr], int(cost_matrix[start, curr]))]
    total_cost = int(cost_matrix[start, curr])

    for step in range(2, n + 1):
        curr_neighbors = adj[curr]
        if len(curr_neighbors) != 2:
            raise ValueError("Invalid node degree in tour")
        nxt = curr_neighbors[0] if curr_neighbors[1] == prev else curr_neighbors[1]
        edge_cost = int(cost_matrix[curr, nxt])
        rows.append((step, node_ids[curr], node_ids[nxt], edge_cost))
        total_cost += edge_cost
        prev, curr = curr, nxt

    if curr != start:
        raise ValueError("Tour did not close at start node")

    return rows, total_cost


def write_tour_csv(filepath, rows):
    with open(filepath, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["step", "node", "next_node", "edge_cost"])
        writer.writerows(rows)


def extract_finite_float(obj, attr_name):
    val = getattr(obj, attr_name, None)
    if val is None:
        return None
    try:
        fval = float(val)
    except (TypeError, ValueError):
        return None
    return fval if math.isfinite(fval) else None


def solve_tsp_milp(node_ids, cost_matrix, t_start):
    n = len(node_ids)
    edges_u = []
    edges_v = []
    edge_costs = []
    edge_index = np.full((n, n), -1, dtype=np.int64)

    idx = 0
    for i in range(n):
        for j in range(i + 1, n):
            edges_u.append(i)
            edges_v.append(j)
            edge_costs.append(float(cost_matrix[i, j]))
            edge_index[i, j] = idx
            edge_index[j, i] = idx
            idx += 1

    m = len(edge_costs)
    c = np.array(edge_costs, dtype=np.float64)
    integrality = np.ones(m, dtype=np.int64)
    bounds = Bounds(np.zeros(m, dtype=np.float64), np.ones(m, dtype=np.float64))

    deg_rows = []
    deg_cols = []
    for e_idx, (u, v) in enumerate(zip(edges_u, edges_v)):
        deg_rows.append(u)
        deg_cols.append(e_idx)
        deg_rows.append(v)
        deg_cols.append(e_idx)

    A = sparse.csc_matrix(
        (np.ones(len(deg_rows), dtype=np.float64), (deg_rows, deg_cols)),
        shape=(n, m),
    )
    lb = np.full(n, 2.0, dtype=np.float64)
    ub = np.full(n, 2.0, dtype=np.float64)

    added_subtours = set()
    iterations = 0
    cuts = 0

    last_status = None
    last_message = ""
    last_dual_bound = None
    last_gap = None
    candidate_rows = None
    candidate_cost = None

    while True:
        elapsed = time.monotonic() - t_start
        remaining = TOTAL_TIME_BUDGET_SECONDS - elapsed
        if remaining <= 0.0:
            last_status = 1
            last_message = "Total 60-second time budget exceeded before proving optimality."
            last_gap = None
            break

        iterations += 1
        res = milp(
            c=c,
            integrality=integrality,
            bounds=bounds,
            constraints=LinearConstraint(A, lb, ub),
            options={"time_limit": float(remaining)},
        )

        last_status = int(res.status)
        last_message = str(res.message)
        last_dual_bound = extract_finite_float(res, "mip_dual_bound")
        last_gap = extract_finite_float(res, "mip_gap")

        if last_status == 2:
            raise RuntimeError(f"Optimization problem is infeasible: {last_message}")
        if last_status not in (0, 1):
            raise RuntimeError(
                f"Solver failed with status {last_status}: {last_message}"
            )

        if res.x is None:
            last_gap = None
            break

        x_rounded = np.rint(res.x).astype(np.int64)
        if not np.all(np.abs(res.x - x_rounded) < 1e-5):
            last_gap = None
            break
        if not np.all((x_rounded == 0) | (x_rounded == 1)):
            last_gap = None
            break

        adj = [[] for _ in range(n)]
        for e_idx in np.flatnonzero(x_rounded):
            u = edges_u[e_idx]
            v = edges_v[e_idx]
            adj[u].append(v)
            adj[v].append(u)

        if any(len(adj[i]) != 2 for i in range(n)):
            last_gap = None
            break

        components = find_connected_components(n, adj)
        if len(components) == 1:
            candidate_rows, candidate_cost = extract_tour_rows(
                node_ids, cost_matrix, adj
            )
            break

        if last_status == 1:
            last_gap = None
            break

        new_rows = []
        new_cols = []
        new_lbs = []
        new_ubs = []
        local_row_idx = 0

        for comp in components:
            comp_key = tuple(sorted(comp))
            if comp_key in added_subtours:
                continue
            added_subtours.add(comp_key)
            k = len(comp_key)
            for a_i in range(k):
                u = comp_key[a_i]
                for b_i in range(a_i + 1, k):
                    v = comp_key[b_i]
                    e_idx = int(edge_index[u, v])
                    new_rows.append(local_row_idx)
                    new_cols.append(e_idx)
            new_lbs.append(-np.inf)
            new_ubs.append(float(k - 1))
            local_row_idx += 1
            cuts += 1

        if local_row_idx == 0:
            raise RuntimeError("Disconnected subtour repeated without new cuts.")

        A_new = sparse.csc_matrix(
            (np.ones(len(new_rows), dtype=np.float64), (new_rows, new_cols)),
            shape=(local_row_idx, m),
        )
        A = sparse.vstack([A, A_new], format="csc")
        lb = np.concatenate([lb, np.array(new_lbs, dtype=np.float64)])
        ub = np.concatenate([ub, np.array(new_ubs, dtype=np.float64)])

    return {
        "candidate_rows": candidate_rows,
        "candidate_cost": candidate_cost,
        "solver_status": last_status,
        "solver_message": last_message,
        "mip_dual_bound": last_dual_bound,
        "mip_gap": last_gap,
        "iterations": iterations,
        "cuts": cuts,
    }


def main():
    if len(sys.argv) != 3:
        sys.stderr.write("Usage: python solver.py input.tsp output_directory\n")
        sys.exit(1)

    input_path = sys.argv[1]
    output_dir = sys.argv[2]

    t_start = time.monotonic()

    try:
        node_ids, coords = parse_tsplib_euc2d(input_path)
        os.makedirs(output_dir, exist_ok=True)

        cost_matrix = compute_distance_matrix(coords)
        baseline_rows, baseline_cost = compute_nearest_neighbor_baseline(
            node_ids, cost_matrix
        )
        write_tour_csv(os.path.join(output_dir, "baseline.csv"), baseline_rows)

        result = solve_tsp_milp(node_ids, cost_matrix, t_start)

        if result["candidate_rows"] is not None:
            write_tour_csv(
                os.path.join(output_dir, "optimal.csv"), result["candidate_rows"]
            )

        elapsed_seconds = time.monotonic() - t_start
        report = {
            "n": len(node_ids),
            "baseline_cost": int(baseline_cost),
            "optimal_cost": (
                int(result["candidate_cost"])
                if result["candidate_cost"] is not None
                else None
            ),
            "solver_status": result["solver_status"],
            "solver_message": result["solver_message"],
            "mip_dual_bound": result["mip_dual_bound"],
            "mip_gap": result["mip_gap"],
            "iterations": int(result["iterations"]),
            "cuts": int(result["cuts"]),
            "elapsed_seconds": float(elapsed_seconds),
        }

        report_path = os.path.join(output_dir, "report.json")
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
            f.write("\n")

    except Exception as exc:
        sys.stderr.write(f"Error: {exc}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
