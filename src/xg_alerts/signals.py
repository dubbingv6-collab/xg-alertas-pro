
def momentum_value(snapshot, side, last_minutes):
    if not snapshot.momentum or snapshot.minute is None:
        return None

    recent = [
        item for item in snapshot.momentum
        if isinstance(item, dict)
        and item.get("m") is not None
        and snapshot.minute - last_minutes < item["m"] <= snapshot.minute
    ]

    if not recent:
        return None

    values = [item.get("v") for item in recent]

    if any(value is None for value in values):
        return None

    total = sum(float(value) for value in values)

    if side == "home":
        return total
    if side == "away":
        return -total

    return None


def xg_increase(snapshot, last_minutes=15):
    if not snapshot.xg_measured:
        return None

    rows = snapshot.xg_per_minute

    if not rows or snapshot.minute is None:
        return None

    recent = [
        row for row in rows
        if isinstance(row, dict)
        and row.get("m") is not None
        and snapshot.minute - last_minutes < row["m"] <= snapshot.minute
    ]

    if not recent:
        return None

    if any(row.get("estimated") is not False for row in recent):
        return None

    first = min(recent, key=lambda row: row["m"])
    last = max(recent, key=lambda row: row["m"])

    start_home = first.get("cum_home")
    start_away = first.get("cum_away")
    end_home = last.get("cum_home")
    end_away = last.get("cum_away")

    values = [start_home, start_away, end_home, end_away]

    if any(value is None for value in values):
        return None

    start = float(start_home) + float(start_away)
    end = float(end_home) + float(end_away)

    return max(0.0, end - start)


def get_signals(snapshot):
    home_xg = snapshot.home_xg
    away_xg = snapshot.away_xg

    xg_diff = None
    if home_xg is not None and away_xg is not None:
        xg_diff = home_xg - away_xg

    sot_diff = None
    if snapshot.home_sot is not None and snapshot.away_sot is not None:
        sot_diff = snapshot.home_sot - snapshot.away_sot

    return {
        "total_xg": snapshot.total_xg,
        "xg_diff": xg_diff,
        "total_sot": snapshot.total_sot,
        "sot_diff": sot_diff,
        "total_shots": snapshot.total_shots,
        "home_momentum_5": momentum_value(snapshot, "home", 5),
        "away_momentum_5": momentum_value(snapshot, "away", 5),
        "home_momentum_10": momentum_value(snapshot, "home", 10),
        "away_momentum_10": momentum_value(snapshot, "away", 10),
        "home_momentum_15": momentum_value(snapshot, "home", 15),
        "away_momentum_15": momentum_value(snapshot, "away", 15),
        "xg_increase_15": xg_increase(snapshot, 15)
    }
