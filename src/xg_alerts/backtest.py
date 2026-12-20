"""İlk alarmdan son alarma kadar tüm alarmların başarı analizi.

Kullanım:
    PYTHONPATH=src python -m xg_alerts.backtest
    PYTHONPATH=src python -m xg_alerts.backtest --log data/alert_log.json
    PYTHONPATH=src python -m xg_alerts.backtest --since 2026-11-01 --until 2026-12-20
    PYTHONPATH=src python -m xg_alerts.backtest --market FT_OVER_2_5 --csv out.csv
    PYTHONPATH=src python -m xg_alerts.backtest --resolve   # açık/bilinmeyenleri API'den yeniden sorgular

Veri kaynağı data/alert_log.json dosyasıdır (ResultTracker yazar).
GitHub Actions'tan almak için: Actions > son çalışma > "alarm-kayitlari"
artifact'ini indirip data/alert_log.json olarak kaydedin.
"""

import argparse
import csv
import json
import math
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

from .tracker import FULL_TIME_MARKETS, HALF_TIME_MARKETS, load_rows


# ----------------------------------------------------------------- yardımcılar

def parse_score(text):
    try:
        home, away = str(text).split("-")
        return int(home), int(away)
    except (ValueError, AttributeError):
        return None


def wilson_interval(won, total, z=1.96):
    """%95 güven aralığı. Az örnekte başarı yüzdesinin ne kadar güvenilir olduğunu gösterir."""
    if total == 0:
        return None
    p = won / total
    denom = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return max(0.0, center - margin), min(1.0, center + margin)


def pct(won, total):
    return f"%{100 * won / total:.1f}" if total else "-"


def ci_text(won, total):
    ci = wilson_interval(won, total)
    if not ci:
        return "-"
    return f"%{100 * ci[0]:.0f}-%{100 * ci[1]:.0f}"


def sent_date(row):
    try:
        return datetime.fromtimestamp(float(row["sent_at"]), tz=timezone.utc)
    except (KeyError, TypeError, ValueError, OSError):
        return None


def minute_bucket(row):
    try:
        minute = int(row.get("minute"))
    except (TypeError, ValueError):
        return "?"
    start = (minute // 15) * 15
    return f"{start:02d}-{start + 14:02d}"


def recompute(row):
    """Kayıtlı skordan sonucu yeniden hesaplar. Skor yoksa None döner."""
    market = row.get("market")
    if market in HALF_TIME_MARKETS:
        score, rule = parse_score(row.get("ht_score")), HALF_TIME_MARKETS[market]
    elif market in FULL_TIME_MARKETS:
        score, rule = parse_score(row.get("final_score")), FULL_TIME_MARKETS[market]
    else:
        return None
    if score is None:
        return None
    return "won" if rule(*score) else "lost"


# ----------------------------------------------------------------- veri hazırlığı

def load_and_filter(path, since=None, until=None, market=None):
    rows = load_rows(path)

    # Aynı maç + aynı pazar iki kez kaydedildiyse ilkini tut.
    seen, unique = set(), []
    for row in sorted(rows, key=lambda r: r.get("sent_at") or 0):
        key = (str(row.get("event_id")), row.get("market"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)

    result = []
    for row in unique:
        when = sent_date(row)
        if since and (not when or when.date() < since):
            continue
        if until and (not when or when.date() > until):
            continue
        if market and row.get("market") != market:
            continue
        result.append(row)
    return result, len(rows) - len(unique)


def resolve_open_rows(rows):
    """Sonucu henüz belli olmayan alarmları API'den tekrar sorgular (BSD_API_TOKEN gerekir)."""
    from .api import BSDClient
    from .normalizer import normalize_event, unwrap
    from .tracker import FINISHED, VOID, _key

    token = os.getenv("BSD_API_TOKEN")
    if not token:
        print("UYARI: BSD_API_TOKEN yok, --resolve atlandı.", file=sys.stderr)
        return 0

    client = BSDClient(token, os.getenv("BSD_API_BASE_URL", "https://sports.bzzoiro.com/api/v2/"))
    fixed = 0
    try:
        for row in rows:
            if row.get("result") in ("won", "lost"):
                continue
            market = row.get("market")
            rule = FULL_TIME_MARKETS.get(market)
            if not rule:
                continue  # İY skoru sonradan güvenilir alınamaz
            try:
                detail = unwrap(client.event_detail(str(row["event_id"])))
                event = normalize_event({"id": row["event_id"], **detail})
            except Exception:
                continue
            if not event or _key(event["status"]) not in FINISHED:
                continue
            h, a = event["home_goals"], event["away_goals"]
            if h is None or a is None:
                continue
            row["final_score"] = f"{h}-{a}"
            row["result"] = "won" if rule(h, a) else "lost"
            fixed += 1
    finally:
        client.session.close()
    return fixed


# ----------------------------------------------------------------- raporlama

def table(title, header, lines):
    out = ["", title, "-" * len(title), " | ".join(header)]
    out.extend(" | ".join(str(c) for c in line) for line in lines)
    return "\n".join(out)


def group_stats(rows, keyfunc):
    groups = defaultdict(Counter)
    for row in rows:
        groups[keyfunc(row)][row.get("result")] += 1
    return groups


def stat_line(label, counter):
    won, lost = counter["won"], counter["lost"]
    done = won + lost
    pending = counter[None] + counter["unknown"]
    return [label, won + lost + pending, won, lost, pending,
            pct(won, done), ci_text(won, done)]


STAT_HEADER = ["", "Toplam", "Tuttu", "Yattı", "Değerlendirilemeyen", "Başarı", "%95 aralık"]


def longest_losing_streak(rows):
    best = current = 0
    for row in rows:
        if row.get("result") == "lost":
            current += 1
            best = max(best, current)
        elif row.get("result") == "won":
            current = 0
    return best


def build_backtest(rows, duplicates=0):
    if not rows:
        return "Seçilen aralıkta kayıtlı alarm yok."

    dates = [d for d in (sent_date(r) for r in rows) if d]
    first, last = min(dates), max(dates)
    total = Counter(r.get("result") for r in rows)
    done = total["won"] + total["lost"]

    out = ["=" * 60, "XG ALERTAS PRO - BACKTEST RAPORU", "=" * 60]
    out.append(f"İlk alarm : {first:%Y-%m-%d %H:%M} UTC")
    out.append(f"Son alarm : {last:%Y-%m-%d %H:%M} UTC")
    out.append(f"Süre      : {(last - first).days + 1} gün")
    out.append(f"Alarm     : {len(rows)} (tekrar eden {duplicates} kayıt çıkarıldı)")
    out.append(f"Sonuçlanan: {done}  | Tuttu: {total['won']}  | Yattı: {total['lost']}")
    out.append(f"Sonuçsuz  : {total[None]} açık, {total['unknown']} bilinmiyor "
               f"(başarı yüzdesine dahil değil)")
    out.append("")
    out.append(f"GENEL BAŞARI: {pct(total['won'], done)}  "
               f"(%95 güven aralığı: {ci_text(total['won'], done)})")
    out.append(f"En uzun üst üste yatan seri: {longest_losing_streak(rows)}")

    # Pazar bazında
    by_market = group_stats(rows, lambda r: r.get("name") or r.get("market"))
    lines = [stat_line(k, v) for k, v in sorted(
        by_market.items(),
        key=lambda kv: -(kv[1]["won"] / max(1, kv[1]["won"] + kv[1]["lost"])))]
    out.append(table("PAZAR BAZINDA", ["Pazar"] + STAT_HEADER[1:], lines))

    # Aylık
    by_month = group_stats(
        rows, lambda r: f"{sent_date(r):%Y-%m}" if sent_date(r) else "?")
    out.append(table("AYLIK", ["Ay"] + STAT_HEADER[1:],
                     [stat_line(k, v) for k, v in sorted(by_month.items())]))

    # Alarm dakikası
    by_minute = group_stats(rows, minute_bucket)
    out.append(table("ALARM DAKİKASINA GÖRE", ["Dakika"] + STAT_HEADER[1:],
                     [stat_line(k, v) for k, v in sorted(by_minute.items())]))

    # Kümülatif başarı (haftalık)
    weekly = defaultdict(Counter)
    for row in rows:
        when = sent_date(row)
        if when:
            year, week, _ = when.isocalendar()
            weekly[f"{year}-H{week:02d}"][row.get("result")] += 1
    cum_won = cum_lost = 0
    lines = []
    for key in sorted(weekly):
        cum_won += weekly[key]["won"]
        cum_lost += weekly[key]["lost"]
        lines.append([key, weekly[key]["won"], weekly[key]["lost"],
                      pct(weekly[key]["won"], weekly[key]["won"] + weekly[key]["lost"]),
                      pct(cum_won, cum_won + cum_lost)])
    out.append(table("HAFTALIK VE KÜMÜLATİF",
                     ["Hafta", "Tuttu", "Yattı", "Haftalık", "Kümülatif"], lines))

    # Tutarlılık kontrolü
    mismatch = []
    for row in rows:
        if row.get("result") in ("won", "lost"):
            again = recompute(row)
            if again and again != row["result"]:
                mismatch.append(row)
    out.append("")
    if mismatch:
        out.append(f"UYARI: {len(mismatch)} alarmın kayıtlı sonucu skorla uyuşmuyor:")
        for row in mismatch[:10]:
            out.append(f"  {row.get('home')} - {row.get('away')} | {row.get('market')} | "
                       f"kayıt={row['result']} | İY={row.get('ht_score')} MS={row.get('final_score')}")
    else:
        out.append("Tutarlılık kontrolü: kayıtlı sonuçlar skorlarla uyumlu.")

    out.append("")
    out.append("Not: Bahis oranı kaydedilmediği için kâr/zarar (ROI) hesaplanamaz, "
               "yalnızca isabet oranı verilir.")
    return "\n".join(out)


def write_csv(rows, path):
    fields = ["sent_at_utc", "event_id", "home", "away", "market", "name",
              "minute", "score", "ht_score", "final_score", "result"]
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            when = sent_date(row)
            writer.writerow({
                "sent_at_utc": f"{when:%Y-%m-%d %H:%M:%S}" if when else "",
                **{k: row.get(k) for k in fields if k != "sent_at_utc"},
            })


def parse_date(text):
    return datetime.strptime(text, "%Y-%m-%d").date()


def main(argv=None):
    parser = argparse.ArgumentParser(description="xG alarm backtest raporu")
    parser.add_argument("--log", default="data/alert_log.json")
    parser.add_argument("--since", type=parse_date, help="YYYY-MM-DD")
    parser.add_argument("--until", type=parse_date, help="YYYY-MM-DD")
    parser.add_argument("--market", help="Örn. FT_OVER_2_5")
    parser.add_argument("--csv", help="Alarm bazlı detay CSV çıktısı")
    parser.add_argument("--resolve", action="store_true",
                        help="Açık/bilinmeyen MS alarmlarını API'den tekrar sorgula")
    parser.add_argument("--save", action="store_true",
                        help="--resolve ile bulunan sonuçları log dosyasına yaz")
    args = parser.parse_args(argv)

    if not os.path.exists(args.log):
        print(f"Log dosyası bulunamadı: {args.log}\n"
              "Actions artifact'i (alarm-kayitlari) indirip bu yola koyun veya --log verin.")
        return 1

    rows, duplicates = load_and_filter(args.log, args.since, args.until, args.market)

    if args.resolve:
        fixed = resolve_open_rows(rows)
        print(f"{fixed} alarm yeniden sonuçlandırıldı.")
        if fixed and args.save:
            all_rows = load_rows(args.log)
            updated = {(str(r["event_id"]), r["market"]): r for r in rows}
            for index, row in enumerate(all_rows):
                key = (str(row.get("event_id")), row.get("market"))
                if key in updated:
                    all_rows[index] = updated[key]
            with open(args.log, "w", encoding="utf-8") as file:
                json.dump(all_rows, file, ensure_ascii=False, indent=1)

    print(build_backtest(rows, duplicates))

    if args.csv:
        write_csv(rows, args.csv)
        print(f"\nDetay CSV yazıldı: {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
