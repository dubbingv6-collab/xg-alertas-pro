
REQUIRED_STATS = {
    "shots_on_target",
    "total_shots"
}


def check_availability(client, event_id):

    result = client.event_availability(event_id)

    if not isinstance(result, dict):
        return {
            "available": False,
            "stats_available": False,
            "xg_available": False,
            "shotmap_available": False,
            "momentum_available": False,
            "stat_keys": set(),
            "missing_stats": REQUIRED_STATS,
            "reason": "Invalid availability response"
        }

    data = result.get("data", result)
    available = data.get("available") or {}
    stat_keys = set(data.get("stat_keys") or [])

    stats_available = available.get("stats") is True
    xg_available = available.get("xg") is True
    shotmap_available = available.get("shotmap") is True
    momentum_available = available.get("momentum") is True

    missing_stats = REQUIRED_STATS - stat_keys

    return {
        "available": (
            stats_available
            and xg_available
            and not missing_stats
        ),
        "stats_available": stats_available,
        "xg_available": xg_available,
        "shotmap_available": shotmap_available,
        "momentum_available": momentum_available,
        "stat_keys": stat_keys,
        "missing_stats": missing_stats,
        "reason": (
            "Required stats and xG available"
            if stats_available and xg_available and not missing_stats
            else "Some required data is unavailable"
        )
    }
