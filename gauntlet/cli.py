"""Command-line interface."""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import yaml

from .replay import FIXTURE, load_live, replay_snapshot
from .report import write_scenario
from .scenario import run_scenario


def _run(args: argparse.Namespace) -> int:
    report = run_scenario(args.scenario)
    print(f'{report["name"]} | {len(report["epochs"])} epochs | seed {report["seed"]}')
    for check in report["checks"]:
        verdict = "PASS" if check["passed"] else "FAIL"
        ratio = "no baseline emission" if check["ratio"] is None else f'{check["ratio"]:.1%}'
        print(f'{verdict} {check["name"]}: {ratio} (max {check["max_ratio"]:.1%})')
    for file in write_scenario(report, args.output):
        print(f"Report: {file}")
    return int(any(not check["passed"] for check in report["checks"]))


def _replay(args: argparse.Namespace) -> int:
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        raise ValueError("timeout must be finite and positive")
    if args.snapshot or args.fixture:
        snapshot = json.loads((FIXTURE if args.fixture else args.snapshot).read_text(encoding="utf-8"))
    else:
        if args.netuid <= 0:
            raise ValueError("netuid must be positive; the root is not a Yuma subnet")
        try:
            snapshot = load_live(args.netuid, args.timeout)
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
            if isinstance(exc, subprocess.TimeoutExpired):
                reason = f"timed out after {args.timeout:g}s"
            else:
                lines = (exc.stderr or "").strip().splitlines()
                reason = lines[-1] if lines else f"SDK exited {exc.returncode}"
            print(f"Could not read Finney netuid {args.netuid}: {reason}. "
                  "Try --fixture for an offline synthetic replay.", file=sys.stderr)
            return 2
        if args.save_snapshot:
            args.save_snapshot.parent.mkdir(parents=True, exist_ok=True)
            args.save_snapshot.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    overrides = {k: v for k, v in {"alpha": args.alpha, "kappa": args.kappa}.items() if v is not None}
    report = replay_snapshot(snapshot, threshold=args.threshold, **overrides)
    print(f'{report["source"]} | netuid {report["netuid"]} | block {report["block"]}')
    print(f'{len(report["flags"])} high-correlation rows vs. last published consensus')
    for flag in report["flags"]:
        print(f'  UID {flag["uid"]}: r={flag["correlation"]:.5f} ({flag["compared_columns"]} columns)')
    if report["what_if"] is not None:
        print(f"What-if: {overrides}")
        for key in ("miner_emission", "validator_emission"):
            changes = [after - before for before, after in
                       zip(report["baseline"][key], report["what_if"][key])]
            index = max(range(len(changes)), key=lambda i: abs(changes[i]))
            print(f'  Largest {key} change: UID {report["uids"][index]}, {changes[index]:+.2%}')
    print(report["notes"])
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(f"Report: {args.output}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="gauntlet", description="Test subnet incentives locally")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="simulate a YAML scenario (trusted Python hooks)")
    run.add_argument("scenario", type=Path)
    run.add_argument("--output", type=Path, default=Path("out"))
    replay = commands.add_parser("replay", help="run a read-only metagraph what-if")
    sources = replay.add_mutually_exclusive_group(required=True)
    sources.add_argument("--netuid", type=int)
    sources.add_argument("--snapshot", type=Path)
    sources.add_argument("--fixture", action="store_true", help="use a bundled synthetic snapshot")
    replay.add_argument("--output", type=Path, help="write JSON here")
    replay.add_argument("--save-snapshot", type=Path, help="cache a successful Finney read")
    replay.add_argument("--timeout", type=float, default=30, help="Finney deadline in seconds")
    replay.add_argument("--threshold", type=float, default=0.995)
    replay.add_argument("--kappa", type=float, help="what-if consensus threshold")
    replay.add_argument("--alpha", type=float, help="what-if fixed-alpha fraction of new bonds")
    args = parser.parse_args(argv)
    if args.command == "replay" and args.save_snapshot and args.netuid is None:
        parser.error("--save-snapshot requires --netuid")
    try:
        return _run(args) if args.command == "run" else _replay(args)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ImportError, yaml.YAMLError) as exc:
        print(f"gauntlet: {exc}", file=sys.stderr)
        return 2
