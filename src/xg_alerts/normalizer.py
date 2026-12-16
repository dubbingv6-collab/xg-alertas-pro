
from .models import MatchSnapshot


def get_number(value):
    try:
        if value is None:
            return None
        return float(value)
    except (ValueError, TypeError):
        return None


def get_integer(value):
    number = get_number(value)
    if number is None:
        return None
    return int(number)


def unwrap(data):
    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        return data["data"]
    return data if isinstance(data, dict) else {}


def normalize_status(value):
    return (
        str(value or "")
        .strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
    )


def normalize_event(raw):
    if not isinstance(raw, dict):
        return None

    event_id = raw.get("id") or raw.get("event_id")
    if event_id is None:
        return None

    home = raw.get("home") or {}
    away = raw.get("away") or {}
    score = raw.get("score") or {}

    if not isinstance(home, dict):
        home = {}

    if not isinstance(away, dict):
        away = {}

    if not isinstance(score, dict):
        score = {}

    return {
        "event_id": str(event_id),
        "home": home.get("name", "Home"),
        "away": away.get("name", "Away"),
        "minute": get_integer(
            raw.get("current_minute", raw.get("minute"))
        ),
        "period": normalize_status(raw.get("period")),
        "status": normalize_status(raw.get("status")),
        "home_goals": get_integer(
            score.get("home", raw.get("home_score"))
        ),
        "away_goals": get_integer(
            score.get("away", raw.get("away_score"))
        )
    }


def measured_xg(side):
    if not isinstance(side, dict):
        return None

    xg = side.get("xg")

    if not isinstance(xg, dict):
        return None

    # Sadece sağlayıcının ölçülmüş olarak işaretlediği xG kabul edilir.
    if xg.get("estimated") is not False:
        return None

    return get_number(xg.get("actual"))


def normalize_shotmap(shotmap):
    if not isinstance(shotmap, list) or not shotmap:
        return None

    counts = {
        "home_sot": 0,
        "away_sot": 0,
        "home_shots": 0,
        "away_shots": 0
    }

    seen = set()

    for shot in shotmap:
        if not isinstance(shot, dict):
            continue

        if shot.get("sit") == "shootout":
            continue

        side = shot.get("home")
        minute = shot.get("min")
        player_id = shot.get("player_id")

        if side is None:
            continue

        key = (side, minute, player_id)

        if key in seen:
            continue

        seen.add(key)

        prefix = "home" if side else "away"
        counts[f"{prefix}_shots"] += 1

        if shot.get("type") in ("goal", "save"):
            counts[f"{prefix}_sot"] += 1

    return counts if seen else None


def extract_incidents(raw_incidents, stats_data):
    if raw_incidents is not None:
        data = unwrap(raw_incidents)
    else:
        data = stats_data

    incidents = data.get("incidents")

    if isinstance(incidents, dict):
        incidents = incidents.get("incidents")

    if not isinstance(incidents, list):
        return None

    return incidents


def is_red_card(incident):
    if not isinstance(incident, dict):
        return False

    values = [
        incident.get("type"),
        incident.get("incident_type"),
        incident.get("card"),
        incident.get("text"),
        incident.get("name")
    ]

    text = " ".join(
        str(value).lower()
        for value in values
        if value is not None
    )

    return (
        "red" in text
        or "kırmızı" in text
        or "sent off" in text
    )


def normalize_stats(event, raw_stats, raw_incidents=None):
    if event is None:
        return None

    if any(
        event.get(key) is None
        for key in ("minute", "home_goals", "away_goals")
    ):
        return None

    data = unwrap(raw_stats)

    stats = data.get("stats") or {}

    if not isinstance(stats, dict):
        stats = {}

    home = stats.get("home") or {}
    away = stats.get("away") or {}

    if not isinstance(home, dict):
        home = {}

    if not isinstance(away, dict):
        away = {}

    home_xg = measured_xg(home)
    away_xg = measured_xg(away)

    xg_measured = (
        home_xg is not None
        and away_xg is not None
    )

    first_half = stats.get("first_half") or {}

    if not isinstance(first_half, dict):
        first_half = {}

    fh_home = first_half.get("home") or {}
    fh_away = first_half.get("away") or {}

    if not isinstance(fh_home, dict):
        fh_home = {}

    if not isinstance(fh_away, dict):
        fh_away = {}

    first_home_xg = measured_xg(fh_home)
    first_away_xg = measured_xg(fh_away)

    first_half_xg_measured = (
        first_home_xg is not None
        and first_away_xg is not None
    )

    shotmap = data.get("shotmap")
    shot_counts = normalize_shotmap(shotmap)

    incidents = extract_incidents(raw_incidents, data)

    red_card = None

    if incidents is not None:
        red_card = any(
            is_red_card(item)
            for item in incidents
        )

    momentum = data.get("momentum") or []
    xg_per_minute = data.get("xg_per_minute") or []

    return MatchSnapshot(
        event_id=event["event_id"],
        home=event["home"],
        away=event["away"],
        minute=event["minute"],
        period=event["period"],
        home_goals=event["home_goals"],
        away_goals=event["away_goals"],
        home_xg=home_xg,
        away_xg=away_xg,
        home_sot=shot_counts["home_sot"] if shot_counts else None,
        away_sot=shot_counts["away_sot"] if shot_counts else None,
        home_shots=shot_counts["home_shots"] if shot_counts else None,
        away_shots=shot_counts["away_shots"] if shot_counts else None,
        xg_measured=xg_measured,
        red_card=red_card,
        first_half_home_xg=first_home_xg,
        first_half_away_xg=first_away_xg,
        first_half_xg_measured=first_half_xg_measured,
        first_half_home_sot=None,
        first_half_away_sot=None,
        first_half_home_shots=None,
        first_half_away_shots=None,
        momentum=momentum if isinstance(momentum, list) else [],
        xg_per_minute=(
            xg_per_minute if isinstance(xg_per_minute, list) else []
        ),
        shotmap=shotmap if isinstance(shotmap, list) else [],
        status=normalize_status(event.get("status"))
    )


def normalize_live_event(raw):
    return normalize_event(raw)
