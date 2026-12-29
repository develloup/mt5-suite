#!/usr/bin/env python3
"""Suite integration of the Common-generated Data Manager store and installed simulator.

The component test owns the fixture, GUI synchronization, and data validation.
Only its public handoff and the simulator's CLI/report contract are consumed.
"""
from datetime import date
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sys
import runpy
from types import SimpleNamespace

workspace = SimpleNamespace(**runpy.run_path(str(Path(__file__).resolve().parents[1]/"packaging/python/workspace_layout.py")))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def validate_handoff(root, scenario):
    """Resolve the component's relative store path inside a disposable workspace."""
    require(isinstance(scenario, dict) and set(scenario) == {
        "store", "provider", "symbol", "timeframe", "calendar", "day", "ticks", "bars"},
        "Invalid Data Manager replay handoff")
    for key in ("store", "provider", "symbol", "timeframe", "calendar", "day"):
        require(isinstance(scenario[key], str) and bool(scenario[key].strip()), "Invalid replay handoff: " + key)
    require(all(type(scenario[key]) is int and scenario[key] > 0 for key in ("ticks", "bars")),
            "Invalid replay handoff counts")
    require(date.fromisoformat(scenario["day"]).isoformat() == scenario["day"], "Invalid replay handoff day")
    relative = PurePosixPath(scenario["store"])
    require(not relative.is_absolute() and not PureWindowsPath(scenario["store"]).drive
            and "\\" not in scenario["store"] and relative.parts and ".." not in relative.parts,
            "Replay handoff must be a relative store path")
    root = root.resolve()
    store = (root / relative).resolve()
    require(store != root and store.is_relative_to(root) and store.is_dir(),
            "Replay handoff store missing or outside disposable workspace")
    return store


def verify_replay(output, report, inputs, root, store, scenario):
    require(report.get("status") == "completed" and report.get("exit_code") == 0,
            "C++ simulator did not complete Python-generated MarketStore replay")
    data = inputs["effective"]["data"]
    require(Path(data["root_dir"]).resolve() == root.resolve() and
            Path(data["market_data_dir"]).resolve() == store.resolve() and
            data["market_data_source"] == scenario["provider"], "C++ replay used the wrong data root/provider")
    result = {"status": report["status"]}
    for label, key, expected in (("Ticks processed", "ticks", scenario["ticks"]),
                                 ("Bars processed", "bars", scenario["bars"])):
        matches = re.findall(r"(?m)^.*?" + label + r"\s*:\s*(\d+)\s*$", output)
        require(len(matches) == 1 and int(matches[0]) == expected,
                f"Wrong C++ replay {label}: {matches!r}")
        result[key] = int(matches[0])
    return result


def replay(simulator, ea, root, store, scenario, *, command, env=None, lock=None):
    # Keep the actual Python-generated store alive until native replay ends.
    # Explicit fixture paths plus the managed root isolate inherited dev paths.
    report_dir = root / "Replay"
    env = {key: value for key, value in (os.environ if env is None else env).items()
           if not key.upper().startswith(("MT5_", "MT5SIM_"))
           and key.upper() not in ("GH_TOKEN", "GITHUB_TOKEN", "MARKETFORGE_INSTALL_ROOT")}
    env.update(workspace.environment(lock,root), MARKETFORGE_HOME=str(root), MARKETFORGE_INFERENCE_BACKEND="lightgbm")
    env[workspace.environment_name(lock,"market_store")]=str(store)
    # Don't accidentally resolve native dependencies from a development PATH.
    if sys.platform == "win32":
        system = Path(os.environ["SystemRoot"])
        env["PATH"] = os.pathsep.join(map(str, (simulator.parent, system / "System32", system)))
    else:
        env["PATH"] = "/usr/bin:/bin"
    day = date.fromisoformat(scenario["day"]).strftime("%d.%m.%Y")
    output = command([str(simulator), "run", "--root-dir", str(root),
                      "--market-data-dir", str(store), "--market-data-provider", scenario["provider"],
                      "--ea", str(ea), "--symbol", scenario["symbol"], "--timeframe", scenario["timeframe"],
                      "--calendar-mode", scenario["calendar"], "--start", day, "--end", day,
                      "--output-dir", str(report_dir)], cwd=root, env=env, timeout=60)
    return verify_replay(output,
                         json.loads((report_dir / "report.json").read_text(encoding="utf-8")),
                         json.loads((report_dir / "inputs.json").read_text(encoding="utf-8")), root, store, scenario)
