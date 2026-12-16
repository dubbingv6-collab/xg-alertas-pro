
from .signals import get_signals


def first_half_period(snapshot):
    return str(snapshot.period or "").strip().lower().replace(" ", "_") in {
        "1h", "first_half", "1", "first"
    }


def second_half_period(snapshot):
    return str(snapshot.period or "").strip().lower().replace(" ", "_") in {
        "2h", "second_half", "2", "second"
    }


def first_half_shot_counts(snapshot):
    if not snapshot.shotmap:
        return None

    counts = {
        "sot": 0,
        "shots": 0,
        "home_sot": 0,
        "away_sot": 0
    }

    seen = set()

    for shot in snapshot.shotmap:
        if not isinstance(shot, dict):
            continue

        minute = shot.get("min")

        if not isinstance(minute, (int, float)) or minute > 45:
            continue

        if shot.get("sit") == "shootout":
            continue

        side = shot.get("home")

        if side is None:
            continue

        key = (side, minute, shot.get("player_id"))

        if key in seen:
            continue

        seen.add(key)

        counts["shots"] += 1

        prefix = "home" if side else "away"

        if shot.get("type") in ("goal", "save"):
            counts["sot"] += 1
            counts[f"{prefix}_sot"] += 1

    return counts if seen else None


def high_quality_chances(snapshot):
    count = 0

    for shot in snapshot.shotmap or []:
        if not isinstance(shot, dict):
            continue

        if shot.get("sit") == "shootout":
            continue

        if shot.get("xg_estimated") is not False:
            continue

        xg = shot.get("xg")

        if isinstance(xg, (int, float)) and xg >= 0.15:
            count += 1

    return count


def evaluate_rules(snapshot):
    alerts = []

    status = (
        str(snapshot.status or "")
        .strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
    )

    live_statuses = {
        "live",
        "inprogress",
        "in_progress",
        "1h",
        "2h",
        "first_half",
        "second_half",
        "first",
        "second",
        ""
    }

    if status not in live_statuses:
        return alerts

    if snapshot.minute is None:
        return alerts

    if snapshot.home_goals is None or snapshot.away_goals is None:
        return alerts

    period = str(snapshot.period or "").strip().lower().replace(" ", "_")

    if period in ("ht", "halftime", "half_time"):
        return alerts

    signals = get_signals(snapshot)

    if not isinstance(signals, dict):
        return alerts

    required_signal_keys = (
        "total_xg",
        "total_sot",
        "total_shots",
        "xg_diff",
        "sot_diff",
        "home_momentum_5",
        "away_momentum_5",
        "home_momentum_10",
        "away_momentum_10",
        "home_momentum_15",
        "away_momentum_15",
        "xg_increase_15"
    )

    if any(key not in signals for key in required_signal_keys):
        return alerts

    minute = snapshot.minute
    hg = snapshot.home_goals
    ag = snapshot.away_goals
    goals = hg + ag

    xg = signals["total_xg"]
    sot = signals["total_sot"]
    shots = signals["total_shots"]
    diff = signals["xg_diff"]

    first_half = first_half_period(snapshot)
    second_half = second_half_period(snapshot)

    fh_xg = snapshot.first_half_total_xg
    fh_counts = first_half_shot_counts(snapshot)

    quality = high_quality_chances(snapshot)

    def add(code, market):
        alerts.append({
            "market": code,
            "name": market,
            "event_id": snapshot.event_id,
            "home": snapshot.home,
            "away": snapshot.away,
            "minute": minute,
            "score": f"{hg}-{ag}"
        })

    # 1. İlk yarı 0.5 üst
    if (
        first_half
        and 12 <= minute <= 40
        and hg == 0 and ag == 0
        and snapshot.first_half_xg_measured
        and fh_xg is not None and fh_xg >= 0.65
        and fh_counts is not None
        and fh_counts["sot"] >= 2
        and fh_counts["shots"] >= 7
        and snapshot.first_half_home_xg is not None
        and snapshot.first_half_away_xg is not None
        and (
            snapshot.first_half_home_xg >= 0.35
            or snapshot.first_half_away_xg >= 0.35
        )
        and (
            signals["home_momentum_5"] is not None
            or signals["away_momentum_5"] is not None
        )
        and max(
            signals["home_momentum_5"] or 0,
            signals["away_momentum_5"] or 0
        ) > 0
    ):
        add("HT_OVER_0_5", "İY 0.5 Üst")

    # 2. İlk yarı 1.5 üst
    if (
        first_half
        and 10 <= minute <= 38
        and goals <= 1
        and snapshot.first_half_xg_measured
        and fh_xg is not None
        and fh_xg >= (1.45 if minute >= 30 else 1.25)
        and fh_counts is not None
        and fh_counts["sot"] >= 4
        and fh_counts["shots"] >= 8
        and quality >= 2
        and snapshot.first_half_home_xg is not None
        and snapshot.first_half_away_xg is not None
        and max(
            snapshot.first_half_home_xg,
            snapshot.first_half_away_xg
        ) >= 0.60
        and (
            (signals["home_momentum_5"] or 0)
            + (signals["away_momentum_5"] or 0)
        ) > 0
    ):
        add("HT_OVER_1_5", "İY 1.5 Üst")

    # 3. Karşılıklı gol var
    blank_xg = None
    blank_sot = None
    blank_momentum = None

    if hg == 0:
        blank_xg = snapshot.home_xg
        blank_sot = snapshot.home_sot
        blank_momentum = signals["home_momentum_15"]
    elif ag == 0:
        blank_xg = snapshot.away_xg
        blank_sot = snapshot.away_sot
        blank_momentum = signals["away_momentum_15"]

    if (
        (second_half or first_half)
        and 25 <= minute <= 75
        and (hg, ag) in ((0, 0), (1, 0), (0, 1))
        and snapshot.xg_measured
        and xg is not None and xg >= 1.30
        and blank_xg is not None and blank_xg >= 0.55
        and blank_sot is not None and blank_sot >= 2
        and sot is not None and sot >= 4
        and blank_momentum is not None
        and blank_momentum > 0
    ):
        add("BTTS_YES", "KG Var")

    # 4. Karşılıklı gol yok
    if (
        35 <= minute <= 80
        and (hg, ag) in ((0, 0), (1, 0), (0, 1))
        and snapshot.xg_measured
        and xg is not None and xg <= 1.20
        and sot is not None
        and snapshot.red_card is False
    ):
        low_xg_side = None

        if (
            snapshot.home_xg is not None
            and snapshot.home_xg <= 0.40
            and snapshot.home_sot is not None
            and snapshot.home_sot <= 1
        ):
            low_xg_side = "home"

        if (
            snapshot.away_xg is not None
            and snapshot.away_xg <= 0.40
            and snapshot.away_sot is not None
            and snapshot.away_sot <= 1
        ):
            low_xg_side = "away"

        if low_xg_side:
            momentum = signals[f"{low_xg_side}_momentum_15"]

            if momentum is not None and momentum <= 0:
                add("BTTS_NO", "KG Yok")

    # 5. Maç sonucu 1
    if (
        25 <= minute <= 80
        and snapshot.xg_measured
        and diff is not None and diff >= 0.35
        and snapshot.home_xg is not None
        and snapshot.home_xg >= 0.60
        and sot is not None
        and signals["sot_diff"] is not None
        and signals["sot_diff"] >= 2
        and (signals["home_momentum_10"] or 0) > 0
        and hg >= ag - 1
        and not (minute > 65 and hg < ag and diff < 0.60)
    ):
        add("FT_HOME", "MS1")

    # 6. Maç sonucu 0
    if (
        55 <= minute <= 90
        and hg == ag
        and snapshot.xg_measured
        and xg is not None
        and xg <= (1.20 if minute > 75 else 1.50)
        and sot is not None and sot <= 5
        and diff is not None and abs(diff) <= 0.45
        and snapshot.red_card is False
        and signals["home_momentum_15"] is not None
        and signals["away_momentum_15"] is not None
        and abs(
            signals["home_momentum_15"]
            - signals["away_momentum_15"]
        ) <= 5
    ):
        add("FT_DRAW", "MS0")

    # 7. Maç sonucu 2
    if (
        25 <= minute <= 80
        and snapshot.xg_measured
        and diff is not None and diff <= -0.35
        and snapshot.away_xg is not None
        and snapshot.away_xg >= 0.60
        and sot is not None
        and signals["sot_diff"] is not None
        and signals["sot_diff"] <= -2
        and (signals["away_momentum_10"] or 0) > 0
        and ag >= hg - 1
        and not (minute > 65 and ag < hg and diff > -0.60)
    ):
        add("FT_AWAY", "MS2")

    # 8. Maç 2.5 üst
    if (
        35 <= minute <= 65
        and goals <= 2
        and snapshot.xg_measured
        and xg is not None
        and xg >= (2.00 if minute >= 60 else 1.70)
        and sot is not None and sot >= 5
        and shots is not None and shots >= 10
        and quality >= 2
        and signals["xg_increase_15"] is not None
        and signals["xg_increase_15"] >= 0.35
    ):
        add("FT_OVER_2_5", "MS 2.5 Üst")

    # 9. Maç 2.5 alt
    if (
        35 <= minute <= 85
        and goals <= 2
        and snapshot.xg_measured
        and xg is not None
        and xg <= (
            0.65 if minute <= 45
            else 1.20 if minute <= 60
            else 1.50
        )
        and sot is not None and sot <= 4
        and signals["xg_increase_15"] is not None
        and signals["xg_increase_15"] <= 0.25
        and snapshot.red_card is False
    ):
        add("FT_UNDER_2_5", "MS 2.5 Alt")

    # 10. İlk yarı 1
    if (
        first_half
        and 15 <= minute <= 40
        and hg >= ag
        and snapshot.first_half_xg_measured
        and snapshot.first_half_home_xg is not None
        and snapshot.first_half_away_xg is not None
        and snapshot.first_half_home_xg
        - snapshot.first_half_away_xg >= (
            0.50 if minute >= 30 and hg == ag else 0.35
        )
        and fh_counts is not None
        and fh_counts["home_sot"] - fh_counts["away_sot"] >= 1
        and (signals["home_momentum_10"] or 0) > 0
    ):
        add("HT_HOME", "İY 1")

    # 11. İlk yarı beraberlik
    if (
        first_half
        and 20 <= minute <= 40
        and hg == ag
        and snapshot.first_half_xg_measured
        and fh_xg is not None
        and fh_xg <= (1.10 if minute > 38 else 0.85)
        and fh_counts is not None
        and fh_counts["sot"] <= 2
        and snapshot.first_half_home_xg is not None
        and snapshot.first_half_away_xg is not None
        and abs(
            snapshot.first_half_home_xg
            - snapshot.first_half_away_xg
        ) <= 0.35
        and snapshot.red_card is False
        and signals["home_momentum_15"] is not None
        and signals["away_momentum_15"] is not None
        and abs(
            signals["home_momentum_15"]
            - signals["away_momentum_15"]
        ) <= 5
    ):
        add("HT_DRAW", "İY 0")

    # 12. İlk yarı 2
    if (
        first_half
        and 15 <= minute <= 40
        and ag >= hg
        and snapshot.first_half_xg_measured
        and snapshot.first_half_home_xg is not None
        and snapshot.first_half_away_xg is not None
        and snapshot.first_half_away_xg
        - snapshot.first_half_home_xg >= (
            0.50 if minute >= 30 and hg == ag else 0.35
        )
        and fh_counts is not None
        and fh_counts["away_sot"] - fh_counts["home_sot"] >= 1
        and (signals["away_momentum_10"] or 0) > 0
    ):
        add("HT_AWAY", "İY 2")

    return alerts
