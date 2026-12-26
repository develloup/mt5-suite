#!/usr/bin/env python3
"""Installed Data Manager qualification, with disposable synthetic data only.

Run with the installed Python interpreter in isolated mode. No provider
downloads, persistent user settings, or production paths are used.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import date, datetime, timezone
import hashlib
from importlib.metadata import version
import json
import locale
import math
import os
import re
import subprocess
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch


def wait_for(app, predicate, *, timeout=60):
    deadline = time.monotonic() + timeout
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    if not predicate():
        raise RuntimeError("Data Manager worker did not finish")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


# Two ticks per minute are required by Common's CandleCalculation contract.
FIXTURE_DAY = date(2025, 1, 7)  # Tuesday, normal FX trading session
FIXTURE_START_MS = int(datetime(2025, 1, 7, 12, tzinfo=timezone.utc).timestamp() * 1000)
FIXTURE_TICKS = 4
FIXTURE_CANDLES = 2


def synthetic_ticks():
    return {
        "timestamp": [FIXTURE_START_MS + offset for offset in (1000, 30000, 61000, 90000)],
        "bidPrice": [1.0350, 1.0351, 1.0352, 1.0351],
        "askPrice": [1.0351, 1.0352, 1.0353, 1.0352],
        "bidVolume": [1., 2., 1., 2.],
        "askVolume": [3., 4., 3., 4.],
    }


def node_rows(records):
    # Node's wire format is timestamp, ask, bid, ask volume, bid volume.
    return list(zip(*(records[key] for key in (
        "timestamp", "askPrice", "bidPrice", "askVolume", "bidVolume")), strict=True))


@contextmanager
def decimal_comma():
    """Use a real non-C numeric locale in this disposable process only."""
    previous = locale.setlocale(locale.LC_NUMERIC)
    try:
        for candidate in ("de_DE.UTF-8", "German_Germany.1252", "de-DE"):
            try:
                locale.setlocale(locale.LC_NUMERIC, candidate)
            except locale.Error:
                continue
            if locale.localeconv()["decimal_point"] == ",":
                break
        else:
            raise RuntimeError("German numeric locale unavailable; cannot qualify price parsing")
        yield
    finally:
        locale.setlocale(locale.LC_NUMERIC, previous)


def require_values(actual, expected, label):
    require(len(actual) == len(expected) and all(
        math.isclose(a, b, rel_tol=0, abs_tol=1e-10)
        for a, b in zip(actual, expected, strict=True)), f"Wrong {label}: {actual!r}")


def verify_records(tick_rows, candle_rows, records):
    require([int(r["time_msc"]) for r in tick_rows] == records["timestamp"], "Wrong stored tick times")
    for key, raw in (("bid", "bidPrice"), ("ask", "askPrice"),
                     ("bid_volume", "bidVolume"), ("ask_volume", "askVolume")):
        require_values([r[key] for r in tick_rows], records[raw], "stored " + key)
    require([int(r["time_msc"]) for r in candle_rows] ==
            [FIXTURE_START_MS, FIXTURE_START_MS + 60000], "Wrong stored candle times")
    require([int(r["tick_count"]) for r in candle_rows] == [2, 2], "Wrong candle tick counts")
    # Native Dukascopy rows have no trade volume; the converter uses bid_volume.
    require_values([r["volume"] for r in candle_rows],
                   [sum(records["bidVolume"][:2]), sum(records["bidVolume"][2:])], "candle volume")
    for side, raw in (("bid", "bidPrice"), ("ask", "askPrice")):
        buckets = [records[raw][:2], records[raw][2:]]
        for field, operation in (("open", lambda v: v[0]), ("high", max),
                                 ("low", min), ("close", lambda v: v[-1])):
            require_values([r[side + "_" + field] for r in candle_rows],
                           [operation(v) for v in buckets], side + " " + field)


def verify_replay(output, report, inputs, root, store):
    require(report.get("status") == "completed" and report.get("exit_code") == 0,
            "C++ simulator did not complete Python-generated MarketStore replay")
    data = inputs["effective"]["data"]
    require(Path(data["root_dir"]).resolve() == root.resolve() and
            Path(data["market_data_dir"]).resolve() == store.resolve() and
            data["market_data_source"] == "dukascopy", "C++ replay used the wrong data root/provider")
    result = {"status": report["status"]}
    for label, key, expected in (("Ticks processed", "ticks", FIXTURE_TICKS),
                                 ("Bars processed", "bars", FIXTURE_CANDLES)):
        matches = re.findall(r"(?m)^.*?" + label + r"\s*:\s*(\d+)\s*$", output)
        require(len(matches) == 1 and int(matches[0]) == expected,
                f"Wrong C++ replay {label}: {matches!r}")
        result[key] = int(matches[0])
    return result


def replay(simulator, ea, root, store):
    # Keep the actual Python-generated store alive until native replay ends.
    # Explicit fixture paths plus the managed root isolate inherited dev paths.
    report_dir = root / "Replay"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("MT5_", "MT5SIM_"))}
    env.update(MARKETFORGE_HOME=str(root), MARKETFORGE_INFERENCE_BACKEND="lightgbm",
               MT5_ROOT=str(root), MT5_STORE=str(store))
    # Don't accidentally resolve native dependencies from a development PATH.
    if sys.platform == "win32":
        system = Path(os.environ["SystemRoot"])
        env["PATH"] = os.pathsep.join(map(str, (simulator.parent, system / "System32", system)))
    else:
        env["PATH"] = "/usr/bin:/bin"
    day = FIXTURE_DAY.strftime("%d.%m.%Y")
    result = subprocess.run([str(simulator), "run", "--root-dir", str(root),
                             "--market-data-dir", str(store), "--market-data-provider", "dukascopy",
                             "--ea", str(ea), "--symbol", "EURUSD", "--timeframe", "M1",
                             "--calendar-mode", "utc", "--start", day, "--end", day,
                             "--output-dir", str(report_dir)], cwd=root, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", timeout=60)
    print(result.stdout, flush=True)
    require(result.returncode == 0, f"Installed C++ replay failed: {result.returncode}")
    return verify_replay(result.stdout,
                         json.loads((report_dir / "report.json").read_text(encoding="utf-8")),
                         json.loads((report_dir / "inputs.json").read_text(encoding="utf-8")), root, store)


def qualify(expected_version: str, simulator: Path, ea: Path):
    from PyQt6.QtCore import QDate, QSettings
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QMessageBox
    import pyarrow.parquet as pq
    from mt5_trading_common.market_data_manager.gui import application
    from mt5_trading_common.market_data_manager.gui.application import create_application, open_window
    from mt5_trading_common.market.ticks.dukascopy import DukascopyTickDownloader
    from mt5_trading_common.market_store.reader import MarketStoreReader

    require(version("mt5-trading-common") == expected_version, "Wrong installed Common version")
    app = create_application("MarketForge Data Manager qualification")
    app.setQuitOnLastWindowClosed(False)
    with tempfile.TemporaryDirectory(prefix="MarketForge data ü ") as temp:
        root = Path(temp)
        native = root / "Dukascopy"
        store = root / "MarketData"
        day = FIXTURE_DAY
        raw = native / "EURUSD" / str(day.year) / (day.strftime("%m.%d") + ".parquet")
        ts = FIXTURE_START_MS
        records = synthetic_ticks()
        # Reproduce the metadata-only root of a fresh GUI installation. No
        # native metadata, coverage or Parquet is manufactured by the test.
        native.mkdir()
        store.mkdir()
        metadata = store / "instruments.local.json"
        metadata.write_text(json.dumps({
            "schema_version": 1,
            "groups": {"Forex/Majors": ["EURUSD"]},
            "descriptions": {"EURUSD": "Euro vs US Dollar"},
            "sources": {"dukascopy": {"EURUSD": "EURUSD"}},
        }), encoding="utf-8")
        original_metadata = metadata.read_bytes()
        calls = []

        def fixture_node(downloader, instrument, requested_day, output):
            require(instrument == "eurusd" and requested_day.date() == day,
                    f"Unexpected fixture request: {instrument} {requested_day}")
            require(locale.localeconv()["decimal_point"] == ",", "Worker did not inherit German numeric locale")
            calls.append(instrument)
            (output / "ticks.json").write_text(json.dumps(node_rows(records)), encoding="utf-8")

        settings = QSettings(str(root / "test-settings.ini"), QSettings.Format.IniFormat)
        errors = []
        def warning(*args, **kwargs):
            errors.append(str(args[2]))
            return QMessageBox.StandardButton.Ok
        with patch.object(QMessageBox, "warning", side_effect=warning), \
                patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            window = open_window(root=root, settings=settings)
            try:
                wait_for(app, lambda: bool(errors) or (window.instruments.rowCount() == 1 and window._thread is None))
                require(not errors, str(errors))
                require(window.isVisible(), "Data Manager window not visible")
                icon = app.windowIcon()
                expected_icon = QIcon(str(Path(application.__file__).with_name("icons") /
                                          "mt5-data-manager.svg"))
                require(not icon.isNull() and not expected_icon.isNull()
                        and window.windowIcon().cacheKey() == icon.cacheKey(),
                        "Data Manager application/window icon missing")
                for size in (16, 32, 48, 256):
                    pixmap = icon.pixmap(size, size)
                    require(not pixmap.isNull() and pixmap.toImage() ==
                            expected_icon.pixmap(size, size).toImage(),
                            f"Wrong Data Manager icon at {size}px")
                require(window.data_source().store_root == store and window.data_source().native_root == native,
                        "Explicit disposable root was not respected")
                require(not (store / "catalog.sqlite").exists(), "Read operation initialized the store")
                require(not any(native.iterdir()), "Read operation wrote native data")
                require(window.instruments.item(0, 0).text() == "EURUSD", "Metadata-only instrument not discovered")
                window.select_visible.click()
                window.start.setDate(QDate(day.year, day.month, day.day))
                window.end.setDate(QDate(day.year, day.month, day.day))
                for check in window.frames:
                    check.setChecked(check.text() == "M1")
                # Date changes can schedule a coverage job; wait for its
                # completion before clicking the actual GUI sync action.
                wait_for(app, lambda: window.synchronize.isEnabled())
                with decimal_comma(), patch.object(DukascopyTickDownloader, "_run_node", fixture_node):
                    window.synchronize.click()
                    wait_for(app, lambda: bool(errors) or (window._thread is None and
                             window.instruments.rowCount() == 1 and
                             window.instruments.item(0, 4).text() == day.isoformat()))
                require(not errors, str(errors))
                require("[DONE] MarketStore revision:" in window.log.toPlainText() and
                        "[PARTIAL]" not in window.log.toPlainText(), window.log.toPlainText())
                require(calls == ["eurusd"], f"Unexpected download calls: {calls}")
                require(window.instruments.item(0, 2).text() == day.isoformat(), "Native inventory missing")
                require((store / "catalog.sqlite").is_file(), "MarketStore was not automatically initialized")
                require(metadata.read_bytes() == original_metadata, "Instrument configuration was changed")
                require((native / "marketdata.json").is_file() and (native / "coverage.sqlite").is_file(),
                        "Native store metadata was not initialized")
                require(pq.read_table(raw).to_pydict() == records, "JSON to Parquet changed tick values")
                original = hashlib.sha256(raw.read_bytes()).hexdigest()
                with MarketStoreReader(store) as reader:
                    tick_rows = [row for block in reader.iter_ticks("dukascopy", "EURUSD", ts, ts+120000) for row in block]
                    candle_rows = [row for block in reader.iter_candles("dukascopy", "EURUSD", "M1", ts, ts+120000) for row in block]
                ticks, candles = len(tick_rows), len(candle_rows)
                require(ticks == FIXTURE_TICKS and candles == FIXTURE_CANDLES, f"Unexpected converted records: ticks={ticks}, candles={candles}")
                verify_records(tick_rows, candle_rows, records)
                # Repeat the same operation: no external request or raw-data
                # rewrite should occur. Catch regressions in coverage/resume.
                wait_for(app, lambda: window.synchronize.isEnabled())
                with patch.object(DukascopyTickDownloader, "_run_node", side_effect=AssertionError("Unexpected repeat download")) as repeat:
                    window.synchronize.click()
                    wait_for(app, lambda: bool(errors) or (window._thread is None and
                             window.instruments.rowCount() == 1 and
                             window.instruments.item(0, 4).text() == day.isoformat()))
                require(not errors and not repeat.called, f"Repeat sync failed: {errors}")
                require("[DONE] MarketStore revision:" in window.log.toPlainText() and
                        "[PARTIAL]" not in window.log.toPlainText(), window.log.toPlainText())
                require(hashlib.sha256(raw.read_bytes()).hexdigest() == original, "Repeat sync changed native input")
                require(metadata.read_bytes() == original_metadata, "Repeat sync changed metadata")
                native_replay = replay(simulator, ea, root, store)
                platform, style = app.platformName(), app.style().objectName().lower()
                require(platform == ("windows" if sys.platform == "win32" else "xcb"), "Wrong Qt platform")
                if sys.platform == "win32":
                    require(style in ("windows11", "windowsvista", "windows"), "Windows style not active")
                return {"platform": platform, "style": style, "window": "shown",
                        "ticks": ticks, "candles": candles, "inventory": True, "icon": True,
                        "decimal_separator": ",", "json_parquet": True, "ohlc": True,
                        "metadata_preserved": True, "repeat_sync": True, "native_replay": native_replay}
            finally:
                window.close()
                app.processEvents()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="Expected installed Python distribution version")
    parser.add_argument("--simulator", type=Path, required=True)
    parser.add_argument("--ea", type=Path, required=True)
    args = parser.parse_args()
    print("[DATA_MANAGER_GUI] " + json.dumps(qualify(args.version, args.simulator.resolve(), args.ea.resolve())))
