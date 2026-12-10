"""Generate a synthetic card-payments SQLite database (no real data)."""
import random
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

MCCS = {5411: "Grocery", 5812: "Restaurants", 5999: "Retail", 4111: "Transport",
        5732: "Electronics", 7011: "Hotels", 4511: "Airlines", 5541: "Fuel"}
COUNTRIES = ["AE", "AE", "AE", "AE", "SA", "IN", "GB", "US", "EG", "QA"]


def build(path: Path, n_tx: int = 20000, seed: int = 7) -> None:
    rng = random.Random(seed)
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE merchants (merchant_id INTEGER PRIMARY KEY, name TEXT, mcc INTEGER,
                            category TEXT, country TEXT);
    CREATE TABLE cards (card_id INTEGER PRIMARY KEY, product TEXT, issuer_country TEXT,
                        opened_on TEXT);
    CREATE TABLE transactions (tx_id INTEGER PRIMARY KEY, card_id INTEGER, merchant_id INTEGER,
                               ts TEXT, amount_aed REAL, channel TEXT, status TEXT,
                               is_fraud INTEGER,
                               FOREIGN KEY(card_id) REFERENCES cards(card_id),
                               FOREIGN KEY(merchant_id) REFERENCES merchants(merchant_id));
    CREATE TABLE audit_log (id INTEGER PRIMARY KEY, actor TEXT, action TEXT, ts TEXT);
    """)
    merchants = []
    for i in range(1, 301):
        mcc = rng.choice(list(MCCS))
        merchants.append((i, f"Merchant {i:03d}", mcc, MCCS[mcc], rng.choice(COUNTRIES)))
    db.executemany("INSERT INTO merchants VALUES (?,?,?,?,?)", merchants)
    cards = [(i, rng.choice(["Classic", "Gold", "Platinum", "Signature", "Business"]),
              rng.choice(COUNTRIES), f"20{rng.randint(15, 26)}-{rng.randint(1, 12):02d}-01")
             for i in range(1, 2001)]
    db.executemany("INSERT INTO cards VALUES (?,?,?,?)", cards)
    start = datetime(2026, 1, 1)
    txs = []
    for i in range(1, n_tx + 1):
        m = rng.choice(merchants)
        fraud = 1 if rng.random() < 0.012 else 0
        amount = round(rng.lognormvariate(4.2, 1.0) * (3 if fraud else 1), 2)
        channel = rng.choice(["ecom", "pos", "pos", "contactless"]) if not fraud else rng.choice(["ecom", "ecom", "pos"])
        status = "declined" if (fraud and rng.random() < 0.4) or rng.random() < 0.03 else "approved"
        ts = start + timedelta(minutes=rng.randint(0, 60 * 24 * 330))
        txs.append((i, rng.randint(1, 2000), m[0], ts.isoformat(timespec="seconds"),
                    amount, channel, status, fraud))
    db.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?,?,?)", txs)
    db.execute("INSERT INTO audit_log VALUES (1,'system','created demo db',?)",
               (datetime(2026, 1, 1).isoformat(),))
    db.commit()
    db.close()


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/payments_demo.db")
    out.parent.mkdir(parents=True, exist_ok=True)
    build(out)
    print(f"Wrote {out}")
