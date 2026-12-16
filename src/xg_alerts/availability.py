
REQUIRED_STATS = {
    "xg",
    "shots_on_target",
    "total_shots"
}


def check_availability(client, event_id):

    result = client.event_availability(event_id)

    if not isinstance(result, dict):
        return {
            "available": False,
            "reason": "Invalid availability response"
        }

    data = result.get("data", result)

    available = data.get("available", {})
    stat_keys = set(data.get("stat_keys", []))

    if available.get("stats") is not True:
        return {
            "available": False,
            "reason": "Stats unavailable"
        }

    if available.get("xg") is not True:
        return {
            "available": False,
            "reason": "xG unavailable"
        }

    missing_stats = REQUIRED_STATS - stat_keys

    if missing_stats:
        return {
            "available": False,
            "reason": "Missing stats: " + ", ".join(
                sorted(missing_stats)
            )
        }

    return {
        "available": True,
        "reason": "Required stats available"
  }
  
