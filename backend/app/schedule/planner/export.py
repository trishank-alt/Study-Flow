from datetime import datetime, timezone
from typing import Any, Dict, List


class ScheduleExportService:
    @staticmethod
    def generate_ics(events: List[Dict[str, Any]]) -> str:
        """
        Generates standard iCalendar (.ics) string for importing into Google Calendar / Apple Calendar.
        """
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Study Planner Flow//V2.0//EN",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH"
        ]

        now_str = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

        for ev in events:
            dt_str = ev.get("date", "").replace("-", "")
            if not dt_str:
                continue
            summary = ev.get("title", "Study Task")
            description = f"Study Planner Event - Type: {ev.get('type', 'general')}"
            
            lines.extend([
                "BEGIN:VEVENT",
                f"UID:event-{ev.get('id', '0')}@studyplanner.local",
                f"DTSTAMP:{now_str}",
                f"DTSTART;VALUE=DATE:{dt_str}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{description}",
                "END:VEVENT"
            ])

        lines.append("END:VCALENDAR")
        return "\r\n".join(lines)
