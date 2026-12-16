"""Piyasa bazında alarm başarısı: python -m xg_alerts.report"""

from collections import Counter, defaultdict

from .tracker import load_rows


def build_report(rows):
    if not rows:
        return "Henüz kayıtlı alarm yok."

    stats = defaultdict(Counter)
    for row in rows:
        stats[row.get("name", row["market"])][row["result"]] += 1

    lines = ["Piyasa | Tuttu | Yattı | Açık | Bilinmiyor | Başarı"]
    for name, c in sorted(stats.items()):
        done = c["won"] + c["lost"]
        rate = f"%{100 * c['won'] / done:.0f}" if done else "-"
        lines.append(
            f"{name} | {c['won']} | {c['lost']} | {c[None]} | "
            f"{c['unknown']} | {rate}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    print(build_report(load_rows("data/alert_log.json")))
