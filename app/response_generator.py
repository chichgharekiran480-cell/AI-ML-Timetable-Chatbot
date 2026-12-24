from datetime import datetime

NO_MATCH_MSG = "No matching timetable entry found."
DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
FIELDS = ["day", "start_time", "end_time", "subject", "session_type",
          "faculty", "course", "semester", "section", "room"]


def sort_key(row):
    day = row.get("day")
    position = DAYS.index(day) if day in DAYS else len(DAYS)
    try:
        time = datetime.strptime(row.get("start_time") or "", "%I:%M %p")
    except ValueError:
        time = datetime.max
    return position, time
def sort_rows(rows):
    return sorted(rows, key=sort_key)

def generate_response(rows, intent=None, max_rows=None):
    # intent is unused: all intents share one format
    if not rows:
        return NO_MATCH_MSG
    if intent == "FACULTY_BY_SUBJECT":
        subject = rows[0].get("subject")
        faculty = list(dict.fromkeys(
            row["faculty"] for row in rows if row.get("faculty")
        ))
        return f"{subject} is taught by {', '.join(faculty)}."

    lines = ["Matching timetable entries:"]
    for row in sorted(rows, key=sort_key)[:max_rows]:
        details = [str(row[f]) for f in FIELDS
                   if row.get(f) is not None and row.get(f) != ""]
        lines.append("- " + " | ".join(details))

    if max_rows is not None and len(rows) > max_rows:
        lines.append(f"...and {len(rows) - max_rows} more.")

    return "\n".join(lines)