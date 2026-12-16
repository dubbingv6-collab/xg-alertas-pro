
def momentum_value(snapshot, side, last_minutes):
    if not snapshot.momentum or snapshot.minute is None:
        return None

    recent = [
        item for item in snapshot.momentum
        if (
            isinstance(item, dict)
            and isinstance(item.get("m"), (int, float))
            and isinstance(item.get("v"), (int, float))
            and snapshot.minute - last_minutes < item["m"] <= snapshot.minute
        )
    ]

    if not recent:
        return None

    total = sum(float(item["v"]) for item in recent)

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

    cutoff = snapshot.minute - last_minutes

    before = []
    recent = []

    for row in rows:
        if not isinstance(row, dict):
            continue

        minute = row.get("m")

        if not isinstance(minute, (int, float)):
            continue

        if minute > snapshot.minute:
            continue

        if minute <= cutoff:
            before.append(row)
        else:
            recent.append(row)

    if not before or not recent:
        return None

    # Son 15 dakikada tahmini veri varsa hesaplama yapma.
    if any(row.get("estimated") is not False for row in recent):
        return None

    before.sort(key=lambda row: row["m"])
    recent.sort(key=lambda row: row["m"])

    start = before[-1]
    end = recent[-1]

    if start.get("estimated") is not False:
        return None

    values = [
        start.get("cum_home"),
        start.get("cum_away"),
        end.get("cum_home"),
        end.get("cum_away")
    ]

    if any(value is None for value in values):
        return None

    start_total = (
        float(start["cum_home"])
        + float(start["cum_away"])
    )

    end_total = (
        float(end["cum_home"])
        + float(end["cum_away"])
    )

    increase = end_total - start_total

    if increase < 0:
        return None

    return increase


def get_signals(snapshot):
    home_xg = snapshot.home_xg
    away_xg = snapshot.away_xg

    xg_diff = None

    if home_xg is not None and away_xg is not None:
        xg_diff = home_xg - away_xg

    sot_diff = None

    if (
        snapshot.home_sot is not None
        and snapshot.away_sot is not None
    ):
        sot_diff = snapshot.home_sot - snapshot.away_sot

    return {
        "total_xg": snapshot.total_xg,
        "xg_diff": xg_diff,
        "total_sot": snapshot.total_sot,
        "sot_diff": sot_diff,
        "total_shots": snapshot.total_shots,

        "home_momentum_5": momentum_value(
            snapshot, "home", 5
        ),
        "away_momentum_5": momentum_value(
            snapshot, "away", 5
        ),
        "home_momentum_10": momentum_value(
            snapshot, "home", 10
        ),
        "away_momentum_10": momentum_value(
            snapshot, "away", 10
        ),
        "home_momentum_15": momentum_value(
            snapshot, "home", 15
        ),
        "away_momentum_15": momentum_value(
            snapshot, "away", 15
        ),

        "xg_increase_15": xg_increase(snapshot, 15)
    }
