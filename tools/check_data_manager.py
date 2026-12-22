#!/usr/bin/env python3
"""Installed Data Manager qualification, with disposable synthetic data only.

Run with the installed Python interpreter in isolated mode. No provider
downloads, persistent user settings, or production paths are used.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import date
import hashlib
from importlib.metadata import version
import json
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


def qualify(expected_version: str):
    from PyQt6.QtCore import QDate, QSettings
    from PyQt6.QtWidgets import QMessageBox
    import pyarrow as pa
    import pyarrow.parquet as pq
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
        day = date(2025, 1, 2)
        raw = native / "EURUSD" / "2025" / "01.02.parquet"
        raw.parent.mkdir(parents=True)
        ts = 1735776000000
        pq.write_table(pa.table({"timestamp": [ts+1000, ts+61000], "bidPrice": [1.01, 1.02],
                                 "askPrice": [1.03, 1.04], "bidVolume": [1., 2.],
                                 "askVolume": [3., 4.]}), raw)
        (native / "marketdata.json").write_text(json.dumps({
            "schema_version": 1, "kind": "ticks", "source": "dukascopy",
            "layout": {"type": "symbol-year-day", "symbol_directory": "{symbol}",
                       "year_directory": "{year}", "file_pattern": "{date}.{format}",
                       "date_format": "%m.%d"},
            "formats": {"default": "parquet", "available": ["parquet"]},
        }), encoding="utf-8")
        with closing(DukascopyTickDownloader._open_coverage_db(native / "coverage.sqlite")) as db:
            db.execute("INSERT INTO coverage (source,symbol,day,status,tick_count,first_tick_ms,last_tick_ms,updated_at) VALUES (?,?,?,?,?,?,?,?)",
                       ("dukascopy", "EURUSD", day.isoformat(), "complete", 2, ts+1000, ts+61000, day.isoformat()))
            db.commit()
        original = hashlib.sha256(raw.read_bytes()).hexdigest()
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
                require(window.data_source().store_root == store and window.data_source().native_root == native,
                        "Explicit disposable root was not respected")
                require(not store.exists(), "Read operation initialized the store")
                require(window.instruments.item(0, 2).text() == day.isoformat(), "Native inventory missing")
                window.start.setDate(QDate(2025, 1, 2))
                window.end.setDate(QDate(2025, 1, 2))
                for check in window.frames:
                    check.setChecked(check.text() == "M1")
                window.create_store.setChecked(True)
                window.convert_only.click()
                wait_for(app, lambda: window._thread is None)
                require(not errors, str(errors))
                require(window.instruments.rowCount() == 1 and
                        window.instruments.item(0, 4).text() == day.isoformat(),
                        "MarketStore inventory not refreshed")
                with MarketStoreReader(store) as reader:
                    ticks = sum(len(block) for block in reader.iter_ticks("dukascopy", "EURUSD", ts, ts+120000))
                    candles = sum(len(block) for block in reader.iter_candles("dukascopy", "EURUSD", "M1", ts, ts+120000))
                require(ticks == candles == 2, f"Unexpected converted records: ticks={ticks}, candles={candles}")
                require(hashlib.sha256(raw.read_bytes()).hexdigest() == original, "Native input was changed")
                platform, style = app.platformName(), app.style().objectName().lower()
                require(platform == ("windows" if sys.platform == "win32" else "xcb"), "Wrong Qt platform")
                if sys.platform == "win32":
                    require(style in ("windows11", "windowsvista", "windows"), "Windows style not active")
                return {"platform": platform, "style": style, "window": "shown",
                        "ticks": ticks, "candles": candles, "inventory": True}
            finally:
                window.close()
                app.processEvents()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="Expected installed Python distribution version")
    args = parser.parse_args()
    print("[DATA_MANAGER_GUI] " + json.dumps(qualify(args.version)))
