#!/usr/bin/env python
from __future__ import annotations

import argparse
import csv
import fnmatch
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Iterable


DEFAULT_ENTITY = os.getenv("WANDB_ENTITY")
DEFAULT_PROJECT = os.getenv("WANDB_PROJECT")
BASE_COLUMNS = ("_step", "_timestamp", "_runtime", "epoch")
EXAMPLES = r"""
Examples:
  1) First-time setup
     python -m pip install wandb
     python .\wbe.py login

  2) Find a run
     python .\wbe.py list-runs --name my-run

  3) Export every scalar chart metric into separate CSV files
     python .\wbe.py export --run run12345 --mode all

  4) Export only train/val metrics
     python .\wbe.py export --run run12345 --mode metrics --metrics "train/*" "val/*"

  5) Export selected metrics
     python .\wbe.py export --run run12345 --mode metrics --metrics train/lr train/loss val/accuracy
"""


def _line(char: str = "-", width: int = 72) -> str:
    return char * width


def _section(title: str) -> None:
    print()
    print(_line("="))
    print(f"  {title}")
    print(_line("="))


def _subsection(title: str) -> None:
    print()
    print(_line("-"))
    print(f"  {title}")
    print(_line("-"))


def _import_wandb():
    try:
        import wandb
        from wandb.errors import CommError
    except ImportError as exc:
        raise SystemExit(
            "Missing dependency: wandb. Install with:\n"
            "  python -m pip install wandb"
        ) from exc
    return wandb, CommError


def _safe_path_part(text: str) -> str:
    text = str(text).strip()
    text = text.replace("@", "_at_")
    text = re.sub(r"[<>:\"|?*\\]+", "_", text)
    text = re.sub(r"\s+", "_", text)
    text = text.strip("._ ")
    return text or "metric"


def _is_scalar(value: Any) -> bool:
    return value is None or isinstance(value, (str, int, float, bool))


def _split_csv_or_args(values: list[str] | None) -> list[str]:
    if not values:
        return []
    out: list[str] = []
    for value in values:
        for part in str(value).split(","):
            part = part.strip()
            if part:
                out.append(part)
    return out


def _metric_output_path(out_dir: Path, metric: str) -> Path:
    parts = [_safe_path_part(part) for part in metric.split("/") if part]
    if not parts:
        parts = [_safe_path_part(metric)]
    if len(parts) == 1:
        return out_dir / f"{parts[0]}.csv"
    return out_dir.joinpath(*parts[:-1]) / f"{parts[-1]}.csv"


def _sampled_metric_rows(run, metric: str, samples: int) -> list[dict[str, Any]]:
    from wandb.apis.public.runs import gql

    query = gql(
        """
        query RunSampledHistory($project: String!, $entity: String!, $name: String!, $specs: [JSONString!]!) {
            project(name: $project, entityName: $entity) {
                run(name: $name) { sampledHistory(specs: $specs) }
            }
        }
        """
    )
    spec = {"keys": ["_step", "epoch", metric], "samples": int(samples)}
    response = run._exec(query, specs=[json.dumps(spec)])
    data = response["project"]["run"]["sampledHistory"][0]
    return [row for row in data if metric in row and row.get(metric) is not None]


def _resolve_run(api, entity: str, project: str, run_ref: str):
    wandb, CommError = _import_wandb()
    path = f"{entity}/{project}/{run_ref}"

    try:
        return api.run(path)
    except CommError:
        pass

    filters = {"$or": [{"display_name": run_ref}, {"name": run_ref}]}
    runs = list(api.runs(f"{entity}/{project}", filters=filters))
    if not runs:
        raise SystemExit(f"Run not found by id/name: {run_ref}")

    runs = sorted(runs, key=lambda r: r.created_at or "", reverse=True)
    if len(runs) > 1:
        print(f"[warn] found {len(runs)} matching runs; using newest: {runs[0].id}", file=sys.stderr)
    return runs[0]


def _select_metrics(rows: list[dict[str, Any]], patterns: list[str], include_system: bool) -> list[str]:
    keys: set[str] = set()
    for row in rows:
        for key, value in row.items():
            if key in BASE_COLUMNS:
                continue
            if not include_system and key.startswith("_"):
                continue
            if _is_scalar(value):
                keys.add(key)

    if patterns:
        selected = [
            key for key in sorted(keys)
            if any(fnmatch.fnmatchcase(key, pattern) for pattern in patterns)
        ]
        missing = [
            pattern for pattern in patterns
            if not any(fnmatch.fnmatchcase(key, pattern) for key in keys)
        ]
        if missing:
            print("[warn] no matching metrics for:", ", ".join(missing), file=sys.stderr)
        return selected

    return sorted(keys)


def _write_metric_csv(out_dir: Path, metric: str, rows: list[dict[str, Any]]) -> int:
    out_path = _metric_output_path(out_dir, metric)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [col for col in BASE_COLUMNS if any(col in row for row in rows)]
    if "_step" not in fieldnames:
        fieldnames.insert(0, "_step")
    fieldnames.append(metric)

    written = 0
    seen: set[tuple[Any, ...]] = set()
    with out_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            if metric not in row or row.get(metric) is None:
                continue
            value = row.get(metric)
            if not _is_scalar(value):
                continue
            dedupe_key = (
                row.get("_step", ""),
                row.get("epoch", ""),
                row.get("_timestamp", ""),
                metric,
                value,
            )
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            writer.writerow({col: row.get(col, "") for col in fieldnames})
            written += 1
    return written


def cmd_login(args: argparse.Namespace) -> None:
    wandb, _ = _import_wandb()
    _section("W&B Login")
    print("Opening the W&B login flow.")
    print("If a browser does not open, paste your API key when prompted.")
    wandb.login(relogin=bool(args.relogin))
    print()
    print("[OK] W&B login complete.")
    print("[NEXT] Try: python .\\wbe.py list-runs")


def cmd_list_runs(args: argparse.Namespace) -> None:
    wandb, _ = _import_wandb()
    api = wandb.Api()
    filters = {}
    if args.name:
        filters = {"display_name": {"$regex": args.name}}
    _section("Run Search")
    print(f"Project : {args.entity}/{args.project}")
    if args.name:
        print(f"Query   : {args.name}")
    else:
        print("Query   : recent runs")
    print(f"Limit   : {args.limit}")
    print()
    print("Searching W&B...")
    runs = api.runs(f"{args.entity}/{args.project}", filters=filters, per_page=args.limit)
    runs = list(runs)[: args.limit]
    if not runs:
        print()
        print("[WARN] No runs found.")
        return

    print()
    print(f"{'#':>2}  {'run id':<10} {'state':<10} {'created_at':<24} display_name")
    print(_line("-"))
    for idx, run in enumerate(runs, start=1):
        print(f"{idx:>2}  {run.id:<10} {run.state:<10} {str(run.created_at):<24} {run.display_name}")
    print()
    print("[NEXT] To export the first result, choose menu option 3 and enter:")
    print(f"       {runs[0].id}")
    print()
    print("       Or run:")
    print(f"       python .\\wbe.py export --run {runs[0].id} --mode all")


def _export_single_run(api, args: argparse.Namespace, run) -> None:
    run_name = run.display_name or run.name or run.id
    safe_run_name = _safe_path_part(run_name)
    out_dir = Path(args.out_dir).expanduser().resolve() / safe_run_name
    out_dir.mkdir(parents=True, exist_ok=True)

    _section(f"Export Run Metrics: {run_name}")
    print(f"Run id   : {run.id}")
    print(f"Run name : {run_name}")
    print(f"State    : {run.state}")
    print(f"URL      : {run.url}")
    print(f"Output   : {out_dir}")
    print()
    print("Scanning W&B history...")

    rows = list(run.scan_history(page_size=args.page_size))
    print(f"History rows: {len(rows)}")
    patterns = _split_csv_or_args(args.metrics)
    if args.mode == "all":
        patterns = []
    elif args.mode == "metrics" and not patterns:
        raise SystemExit("--mode metrics requires --metrics")

    metrics = _select_metrics(rows, patterns=patterns, include_system=bool(args.include_system))
    if not metrics:
        print(f"[Warn] No metrics selected for run {run_name}. Skipping.")
        return
    print(f"Selected metrics: {len(metrics)}")
    if patterns:
        print("Patterns:", ", ".join(patterns))

    manifest = {
        "entity": args.entity,
        "project": args.project,
        "run_id": run.id,
        "run_name": run_name,
        "run_url": run.url,
        "mode": args.mode,
        "patterns": patterns,
        "history_rows": len(rows),
        "metric_count": len(metrics),
        "metrics": {},
    }

    _subsection("Writing CSV files")
    for metric in metrics:
        metric_rows = rows
        if metric.startswith("val/") and bool(args.chart_val):
            try:
                sampled_rows = _sampled_metric_rows(run, metric, samples=int(args.chart_samples))
                if sampled_rows:
                    metric_rows = sampled_rows
                    print(f"  [chart] {metric} uses W&B sampled chart history ({len(sampled_rows)} rows)")
            except Exception as exc:
                print(f"  [warn] chart history failed for {metric}; fallback to scan_history: {exc}")

        written = _write_metric_csv(out_dir, metric, metric_rows)
        rel_path = _metric_output_path(Path("."), metric)
        manifest["metrics"][metric] = {"file": str(rel_path), "rows": written}
        print(f"  {metric:<45} -> {rel_path} ({written} rows)")

    with (out_dir / "_manifest.json").open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    with (out_dir / "_columns.txt").open("w", encoding="utf-8") as f:
        for metric in metrics:
            f.write(metric + "\n")

    with (out_dir / "_summary.json").open("w", encoding="utf-8") as f:
        json.dump(dict(run.summary), f, ensure_ascii=False, indent=2, default=str)

    with (out_dir / "_config.json").open("w", encoding="utf-8") as f:
        json.dump(dict(run.config), f, ensure_ascii=False, indent=2, default=str)

    _section(f"Export Complete: {run_name}")
    print(f"Output folder : {out_dir}")
    print(f"Metric files  : {len(metrics)}")
    print()
    print("Helper files:")
    print(f"  - {out_dir / '_manifest.json'}")
    print(f"  - {out_dir / '_columns.txt'}")
    print(f"  - {out_dir / '_summary.json'}")
    print(f"  - {out_dir / '_config.json'}")
    print()


def cmd_export(args: argparse.Namespace) -> None:
    wandb, _ = _import_wandb()
    api = wandb.Api(timeout=int(args.timeout))

    # Support exporting all runs in the project
    if args.run.lower() == "all":
        _section("Exporting ALL Runs")
        runs = list(api.runs(f"{args.entity}/{args.project}"))
        if not runs:
            print("No runs found in this project.")
            return
        print(f"Found {len(runs)} runs in project. Starting batch export...")
        for run in runs:
            try:
                _export_single_run(api, args, run)
            except Exception as exc:
                print(f"[Error] Failed to export run {run.id}: {exc}")
        print("\n[OK] All runs exported successfully.")
        return

    # Support multiple runs separated by commas
    run_inputs = [r.strip() for r in args.run.split(",") if r.strip()]
    if len(run_inputs) > 1:
        _section(f"Exporting {len(run_inputs)} Specified Runs")
        for r_in in run_inputs:
            try:
                run = _resolve_run(api, args.entity, args.project, r_in)
                _export_single_run(api, args, run)
            except Exception as exc:
                print(f"[Error] Failed to export run {r_in}: {exc}")
        print("\n[OK] Selected runs exported successfully.")
        return

    # Single run export
    run = _resolve_run(api, args.entity, args.project, args.run)
    _export_single_run(api, args, run)
    print("\n[OK] Export complete.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Export W&B run metrics into separate CSV files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=EXAMPLES,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    login = sub.add_parser("login", help="Log in to W&B on this machine.")
    login.add_argument("--relogin", action="store_true", help="Force W&B relogin.")
    login.set_defaults(func=cmd_login)

    list_runs = sub.add_parser("list-runs", help="List recent runs.")
    list_runs.add_argument("--entity", default=DEFAULT_ENTITY, required=DEFAULT_ENTITY is None)
    list_runs.add_argument("--project", default=DEFAULT_PROJECT, required=DEFAULT_PROJECT is None)
    list_runs.add_argument("--name", default="", help="Optional display-name regex.")
    list_runs.add_argument("--limit", type=int, default=20)
    list_runs.set_defaults(func=cmd_list_runs)

    export = sub.add_parser("export", help="Export a run into per-metric CSV files.")
    export.add_argument("--entity", default=DEFAULT_ENTITY, required=DEFAULT_ENTITY is None)
    export.add_argument("--project", default=DEFAULT_PROJECT, required=DEFAULT_PROJECT is None)
    export.add_argument("--run", required=True, help="Run id, exact run display name, 'all' for all runs, or comma-separated list of run ids.")
    export.add_argument(
        "--mode",
        choices=("all", "metrics"),
        default="all",
        help="Export all scalar chart metrics or only metrics matched by --metrics.",
    )
    export.add_argument(
        "--metrics",
        nargs="*",
        help=(
            "Metric names or glob patterns. Examples: train/lr val/* "
            "or \"train/lr,train/loss,val/competition_I2T_text_R@10\""
        ),
    )
    export.add_argument(
        "--out-dir",
        default="./wandb_exports",
        help="Base output directory.",
    )
    export.add_argument("--page-size", type=int, default=1000)
    export.add_argument("--timeout", type=int, default=90, help="W&B API timeout in seconds.")
    export.add_argument(
        "--chart-val",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="For val/* metrics, use W&B sampled chart history to match web CSV export.",
    )
    export.add_argument(
        "--chart-samples",
        type=int,
        default=50,
        help="Sample count for W&B sampled chart history used by val/* metrics.",
    )
    export.add_argument(
        "--include-system",
        action="store_true",
        help="Also export W&B system keys that start with underscore.",
    )
    export.set_defaults(func=cmd_export)

    return parser


def main(argv: Iterable[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
