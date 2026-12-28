"""Find bulletin paths at one date in a fictional fleet. Integer days, exclusive end."""

import sqlite3

# Garage, motor, vehicle, from, until. Motors can be shared across garages.
FITS = [
    ("east", "M", "v1", 1, 10),
    ("east", "M", "v2", 7, 15),
    ("west", "M", "v3", 1, 15),
]
NOTICES = [
    ("east", "v1", "N", 1, 12),
    ("east", "v2", "N", 8, 15),
    ("west", "v3", "Z", 1, 15),
]


def paths(garage, day):
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE fit(site, motor, vehicle, start, end)")
        db.execute("CREATE TABLE notice(site, vehicle, bulletin, start, end)")
        db.executemany("INSERT INTO fit VALUES (?,?,?,?,?)", FITS)
        db.executemany("INSERT INTO notice VALUES (?,?,?,?,?)", NOTICES)
        return db.execute(
            """SELECT f.motor, f.vehicle, n.bulletin
               FROM fit AS f JOIN notice AS n
               ON f.site = n.site AND f.vehicle = n.vehicle
               WHERE f.site = ? AND f.motor = 'M'
                 AND f.start <= ? AND ? < f.end
                 AND n.start <= ? AND ? < n.end
               ORDER BY f.vehicle, n.bulletin""",
            (garage, day, day, day, day),
        ).fetchall()
    finally:
        db.close()


if __name__ == "__main__":
    for day in (7, 8, 10):
        proof = paths("east", day)
        print(day, sorted({p[2] for p in proof}), proof)
