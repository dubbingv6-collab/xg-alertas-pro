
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
            "missing_stats": REQUIRED_STATS.copy(),
            "reason": "Invalid availability response"
        }

    data = result.get("data", result)

    if not isinstance(data, dict):
        data = {}

    available = data.get("available") or {}

    if not isinstance(available, dict):
        available = {}

    raw_keys = data.get("stat_keys") or []

    if isinstance(raw_keys, (list, tuple, set)):
        stat_keys = set(raw_keys)
    else:
        stat_keys = set()

    stats_available = available.get("stats") is True
    xg_available = available.get("xg") is True
    shotmap_available = available.get("shotmap") is True
    momentum_available = available.get("momentum") is True

    missing_stats = REQUIRED_STATS - stat_keys

    # Şut verisi shotmap veya stat_keys üzerinden sağlanabilir.
    shots_available = (
        shotmap_available
        or not missing_stats
    )

    is_available = (
        stats_available
        and xg_available
        and shots_available
    )

    if is_available:
        reason = "Required stats, xG and shot data available"
    else:
        missing = []

        if not stats_available:
            missing.append("stats")

        if not xg_available:
            missing.append("xG")

        if not shots_available:
            missing.append("shot data")

        reason = "Missing: " + ", ".join(missing)

    return {
        "available": is_available,
        "stats_available": stats_available,
        "xg_available": xg_available,
        "shotmap_available": shotmap_available,
        "momentum_available": momentum_available,
        "shots_available": shots_available,
        "stat_keys": stat_keys,
        "missing_stats": (
            missing_stats if not shotmap_available else set()
        ),
        "reason": reason
    }
