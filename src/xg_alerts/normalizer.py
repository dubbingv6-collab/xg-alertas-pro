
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


def normalize_live_event(raw):

    event_id = raw.get("id") or raw.get("event_id")

    if event_id is None:
        return None

    home = raw.get("home") or {}
    away = raw.get("away") or {}

    score = raw.get("score") or {}

    return {
        "event_id": str(event_id),

        "home": home.get("name", "Home"),
        "away": away.get("name", "Away"),

        "minute": get_integer(
            raw.get("current_minute")
        ),

        "period": str(
            raw.get("period", "")
        ).lower(),

        "home_goals": get_integer(
            score.get("home", raw.get("home_score"))
        ),

        "away_goals": get_integer(
            score.get("away", raw.get("away_score"))
        )
    }


def normalize_stats(event, stats):

    data = stats.get("data", stats)

    team_stats = data.get("stats", {})

    home_stats = team_stats.get("home", {})
    away_stats = team_stats.get("away", {})

    home_xg_data = home_stats.get("xg") or {}
    away_xg_data = away_stats.get("xg") or {}

    home_xg = None
    away_xg = None

    home_measured = (
        home_xg_data.get("estimated") is False
    )

    away_measured = (
        away_xg_data.get("estimated") is False
    )

    if home_measured:
        home_xg = get_number(
            home_xg_data.get("actual")
        )

    if away_measured:
        away_xg = get_number(
            away_xg_data.get("actual")
        )

    valid_xg = (
        home_xg is not None
        and away_xg is not None
        and home_measured
        and away_measured
    )

    if None in (
        event.get("minute"),
        event.get("home_goals"),
        event.get("away_goals")
    ):
        return None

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

        home_sot=get_integer(
            home_stats.get("shots_on_target")
        ),

        away_sot=get_integer(
            away_stats.get("shots_on_target")
        ),

        home_shots=get_integer(
            home_stats.get("total_shots")
        ),

        away_shots=get_integer(
            away_stats.get("total_shots")
        ),

        xg_measured=valid_xg
    )
