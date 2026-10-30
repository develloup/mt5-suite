"""Deterministic, synthetic EURUSD tick store; no network/Python ML packages."""
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import struct


def generate(root: Path):
    store = root / "MarketData"
    store.mkdir(parents=True)
    db = sqlite3.connect(store / "catalog.sqlite")
    db.executescript("""
        CREATE TABLE meta(name TEXT, value INTEGER);
        INSERT INTO meta VALUES('revision',1);
        CREATE TABLE partitions(dataset TEXT,day INTEGER,begin_revision INTEGER,end_revision INTEGER,state TEXT);
        CREATE TABLE blocks(dataset TEXT,day INTEGER,begin_revision INTEGER,ordinal INTEGER,path TEXT,first_ms INTEGER,last_ms INTEGER);
    """)
    dataset = json.dumps(["dukascopy", "EURUSD", "ticks", "base"], separators=(",", ":"))
    start = int(datetime(2026, 1, 5, tzinfo=timezone.utc).timestamp()) * 1000
    records = {}
    for i in range(6000):
        timestamp = start + i * 60_000
        bid = 1.1 + .002 * math.sin(i / 80) + .0002 * math.sin(i / 7) + .0000002 * i
        record = struct.pack("<qdddQdddII", timestamp, bid, bid + .0002, bid, 1, 1., 1., 1., 6, 255)
        records.setdefault(timestamp // 86_400_000, []).append(record)
    candle_dataset = json.dumps(["dukascopy", "EURUSD", "candles", "M1"], separators=(",", ":"))
    for day, ticks in records.items():
        candles = []
        for tick in ticks:
            timestamp, bid, ask = struct.unpack_from("<qdd", tick)
            values = [bid] * 4 + [ask] * 4 + [.0002] * 5 + [0., 1., 0., 0.]
            candles.append(struct.pack("<q17d5q", timestamp, *values, 0, 0, 1, 1, 0))
        for schema, record_size, kind, identity, rows in [
                (1, 72, "ticks", dataset, ticks), (2, 184, "m1", candle_dataset, candles)]:
            payload = b"".join(rows)
            first = struct.unpack_from("<q", rows[0])[0]
            last = struct.unpack_from("<q", rows[-1])[0]
            name = f"{kind}-{day}.mds"
            header = struct.pack("<8sIIQQqq32s", b"MT5MDS01", 1, schema, len(rows), record_size, first, last,
                                 hashlib.sha256(payload).digest())
            (store / name).write_bytes(header + payload)
            db.execute("INSERT INTO partitions VALUES(?,?,1,NULL,'complete')", (identity, day))
            db.execute("INSERT INTO blocks VALUES(?,?,1,0,?,?,?)", (identity, day, name, first, last))
    db.commit()
    db.close()
    return store
