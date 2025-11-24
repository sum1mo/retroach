import os
import csv
import json
import time
import requests
from datetime import datetime
from pathlib import Path

INPUT_FILE = "allgames.jsonl"       # your input JSONL filename
CHECKPOINT_FILE = "checkpoint.txt"
OUTPUT_FILE = "final.csv"

USERNAME = os.getenv("RETROACH_USERNAME")
API_KEY = os.getenv("RETROACH_API_KEY")

if not USERNAME or not API_KEY:
    raise RuntimeError("Missing environment variables: RETROACH_USERNAME or RETROACH_API_KEY")

# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------

def retry_get(url, params, retries=5, delay=2):
    """GET request with retry + backoff."""
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            else:
                print(f"HTTP {r.status_code}: {r.text}")
        except Exception as e:
            print(f"Error: {e}")

        sleep_time = delay * (2 ** attempt)
        print(f"Retrying in {sleep_time}s...")
        time.sleep(sleep_time)

    raise RuntimeError(f"Failed after {retries} retries: {url}")

def to_local_date(date_str):
    """Keep only YYYY-MM-DD. Input may have time or timezone."""
    try:
        # Try full datetime
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.date().isoformat()
    except:
        # Try plain date
        try:
            return datetime.strptime(date_str, "%Y-%m-%d").date().isoformat()
        except:
            return ""

# ---------------------------------------------------------------------
# Load checkpoint (list of processed IDs)
# ---------------------------------------------------------------------

processed = set()
if Path(CHECKPOINT_FILE).exists():
    with open(CHECKPOINT_FILE, "r") as f:
        for line in f:
            processed.add(line.strip())

# ---------------------------------------------------------------------
# Prepare CSV
# ---------------------------------------------------------------------

FIELDNAMES = [
    "ID", "URL", "Title", "ConsoleID", "ConsoleName", "Genre", "Released",
    "NumAchievements", "Points", "RetroPoints",
    "TimesUsedInBeatMedian", "TimesUsedInHardcoreBeatMedian",
    "MedianTimeToBeat", "MedianTimeToBeatHardcore",
    "TimesUsedInCompletionMedian", "TimesUsedInMasteryMedian",
    "MedianTimeToComplete", "MedianTimeToMaster",
    "AchievementMinDate", "AchievementMaxDate",
    "NumDistinctPlayers", "NumDistinctPlayersCasual", "NumDistinctPlayersHardcore",
    "NumMasteryCasual", "MasteryCasualPercentage", "NumMasteryHardcore", "MasteryHardcorePercentage"
]

write_header = not Path(OUTPUT_FILE).exists()
csvfile = open(OUTPUT_FILE, "a", newline="", encoding="utf-8")
writer = csv.DictWriter(csvfile, FIELDNAMES)
if write_header:
    writer.writeheader()

# ---------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------

with open(INPUT_FILE, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip():
            continue

        base = json.loads(line)

        game_id = str(base["ID"])
        if game_id in processed:
            continue

        print(f"Processing ID={game_id}  Title={base['Title']}")

        # -------------------------------------------------------------
        # API CALL 1: Extended metadata
        # -------------------------------------------------------------
        params = {"z": USERNAME, "y": API_KEY, "i": game_id}

        ext = retry_get(
            "https://retroachievements.org/API/API_GetGameExtended.php",
            params
        )

        # -------------------------------------------------------------
        # Extract required fields from extended API
        # -------------------------------------------------------------
        title = ext.get("Title", base.get("Title"))
        console_id = ext.get("ConsoleID", base.get("ConsoleID"))
        console_name = ext.get("ConsoleName", base.get("ConsoleName"))
        genre = ext.get("Genre", "")
        released = to_local_date(ext.get("Released", ""))

        num_distinct_players = ext.get("NumDistinctPlayers", 0)
        num_casual = ext.get("NumDistinctPlayersCasual", 0)
        num_hardcore = ext.get("NumDistinctPlayersHardcore", 0)

        # RetroPoints, MinDate, MaxDate
        retro_points = 0
        achievement_dates = []

        achs = ext.get("Achievements", {})

        # Calculate:
        # - RetroPoints = sum(Points * TrueRatio)
        # - Min/Max date = min/max(DateCreated, DateModified)
        # - Mastery = lowest NumAwarded / total players
        min_awarded = None
        min_awarded_hc = None

        for a in achs.values():
            pts = a.get("Points", 0)
            tr = a.get("TrueRatio", 0)
            retro_points += tr

            # Track achievement dates
            for d in ["DateCreated", "DateModified"]:
                if a.get(d):
                    achievement_dates.append(to_local_date(a[d]))

            awarded = a.get("NumAwarded")
            awarded_hc = a.get("NumAwardedHardcore")

            if awarded is not None:
                if min_awarded is None or awarded < min_awarded:
                    min_awarded = awarded
            if awarded_hc is not None:
                if min_awarded_hc is None or awarded_hc < min_awarded_hc:
                    min_awarded_hc = awarded_hc

        # Min/max achievement date
        ach_min = min(achievement_dates) if achievement_dates else ""
        ach_max = max(achievement_dates) if achievement_dates else ""

        # Mastery percentages
        mastery_casual = (
            (min_awarded / num_casual * 100) if min_awarded and num_casual else 0
        )
        mastery_hardcore = (
            (min_awarded_hc / num_hardcore * 100) if min_awarded_hc and num_hardcore else 0
        )

        mastery_casual = f"{mastery_casual:.2f}"
        mastery_hardcore = f"{mastery_hardcore:.2f}"

        # -------------------------------------------------------------
        # API CALL 2: Progression
        # -------------------------------------------------------------
        prog = retry_get(
            "https://retroachievements.org/API/API_GetGameProgression.php",
            params
        )

        out_row = {
            "ID": game_id,
            "URL": '=HYPERLINK("https://retroachievements.org/game/' + game_id + '")',
            "Title": title,
            "ConsoleID": console_id,
            "ConsoleName": console_name,
            "Genre": genre,
            "Released": released,
            "NumAchievements": ext.get("NumAchievements", 0),
            "TimesUsedInBeatMedian": prog.get("TimesUsedInBeatMedian", 0),
            "TimesUsedInHardcoreBeatMedian": prog.get("TimesUsedInHardcoreBeatMedian", 0),
            "MedianTimeToBeat": prog.get("MedianTimeToBeat", 0),
            "MedianTimeToBeatHardcore": prog.get("MedianTimeToBeatHardcore", 0),
            "TimesUsedInCompletionMedian": prog.get("TimesUsedInCompletionMedian", 0),
            "TimesUsedInMasteryMedian": prog.get("TimesUsedInMasteryMedian", 0),
            "MedianTimeToComplete": prog.get("MedianTimeToComplete", 0),
            "MedianTimeToMaster": prog.get("MedianTimeToMaster", 0),
            "AchievementMinDate": ach_min,
            "AchievementMaxDate": ach_max,
            "Points": ext.get("Points", base.get("Points", 0)),
            "RetroPoints": retro_points,
            "NumDistinctPlayers": num_distinct_players,
            "NumDistinctPlayersCasual": num_casual,
            "NumDistinctPlayersHardcore": num_hardcore,
            "NumMasteryCasual": min_awarded,
            "MasteryCasualPercentage": mastery_casual,
            "NumMasteryHardcore": min_awarded_hc,
            "MasteryHardcorePercentage": mastery_hardcore
        }

        writer.writerow(out_row)

        # -------------------------------------------------------------
        # Update checkpoint
        # -------------------------------------------------------------
        with open(CHECKPOINT_FILE, "a") as ck:
            ck.write(game_id + "\n")

        print(f"Done ID={game_id}")

csvfile.close()
print("Completed.")
