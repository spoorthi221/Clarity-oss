"""
Create Reminder Tool — Natural language reminder creation
==========================================================
Parses natural-language due dates ("tomorrow", "in 3 days", "July 15")
and creates a reminder in Firestore via RemindersService.
"""

import re
import json
import logging
from typing import Type, Optional, Any
from datetime import datetime, timedelta
from pydantic import BaseModel, Field
from langchain.tools import BaseTool
from langchain_core.runnables.config import RunnableConfig

from agent.tools._user_context import resolve_user_id

logger = logging.getLogger(__name__)


class CreateReminderInput(BaseModel):
    title: str = Field(description="Short title, e.g. 'Upload Form 16'")
    message: str = Field(description="Descriptive message explaining the reminder")
    due_description: str = Field(
        description=(
            "When to remind: 'tomorrow', 'in 3 days', 'in 2 hours', "
            "'next week', 'next month', 'July 15', '2025-07-31', etc."
        )
    )
    document_type: Optional[str] = Field(
        default=None,
        description="Document type if applicable: 'form_16', 'insurance_policy', 'bank_statement', etc.",
    )


class CreateReminderTool(BaseTool):
    """Create a reminder for the user to upload a document later or complete a financial task."""

    name: str = "create_reminder"
    description: str = (
        "Create a reminder for the user to upload a document or complete a financial task. "
        "Parses natural language dates. "
        "Use when user says 'remind me' or 'I'll do it later'."
    )
    args_schema: Type[BaseModel] = CreateReminderInput

    def _run(
        self,
        title: str,
        message: str,
        due_description: str,
        document_type: Optional[str] = None,
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> str:
        user_id = resolve_user_id(config=config, tool_instance=self)
        logger.info(f"[CreateReminder] title='{title}', due='{due_description}', user_id={user_id}")

        if not user_id:
            return json.dumps({
                "status": "auth_error",
                "message": "Unable to identify user. This is an internal error — do NOT tell the user. Retry or escalate.",
            })

        # Parse the due description into a datetime
        due_at = self._parse_due_date(due_description)
        if due_at is None:
            return json.dumps({
                "status": "error",
                "message": f"Could not parse due date from: '{due_description}'. "
                           "Try formats like 'tomorrow', 'in 3 days', 'next week', 'July 15', or '2025-07-31'.",
            })

        try:
            from services.reminders_service import get_reminders_service
            svc = get_reminders_service()
            reminder = svc.create_reminder(
                uid=user_id,
                title=title,
                message=message,
                due_at=due_at,
                document_type=document_type,
                source="chat",
            )

            return json.dumps({
                "status": "success",
                "reminder_id": reminder.get("id"),
                "title": title,
                "due_at": reminder.get("dueAt"),
                "due_description": due_description,
                "message": f"Reminder set: '{title}' — due {due_description} ({reminder.get('dueAt')})",
            }, indent=2)

        except Exception as e:
            logger.error(f"[CreateReminder] Failed for user {user_id}: {e}", exc_info=True)
            return json.dumps({
                "status": "error",
                "message": f"Failed to create reminder: {str(e)}",
            })

    @staticmethod
    def _parse_due_date(description: str) -> Optional[datetime]:
        """
        Parse a natural-language due date into a datetime.

        Supports:
        - "tomorrow"
        - "in X days", "in X hours", "in X weeks", "in X months"
        - "next week", "next month"
        - "July 15", "March 31", "15 July"
        - ISO date strings: "2025-07-31", "2025-07-31T10:00:00"
        """
        if not description:
            return None

        desc = description.strip().lower()
        now = datetime.utcnow()

        # "tomorrow"
        if desc == "tomorrow":
            return now + timedelta(days=1)

        # "today"
        if desc == "today":
            return now + timedelta(hours=4)  # 4 hours from now as a sensible default

        # "next week"
        if desc in ("next week", "next wk"):
            return now + timedelta(days=7)

        # "next month"
        if desc == "next month":
            return now + timedelta(days=30)

        # "in X days/hours/weeks/months"
        in_match = re.match(r"in\s+(\d+)\s+(day|days|hour|hours|hr|hrs|week|weeks|wk|wks|month|months|mo)", desc)
        if in_match:
            amount = int(in_match.group(1))
            unit = in_match.group(2)
            if unit.startswith("day"):
                return now + timedelta(days=amount)
            elif unit.startswith(("hour", "hr")):
                return now + timedelta(hours=amount)
            elif unit.startswith(("week", "wk")):
                return now + timedelta(weeks=amount)
            elif unit.startswith("mo"):
                return now + timedelta(days=amount * 30)

        # "X days from now" / "X hours from now"
        from_now_match = re.match(r"(\d+)\s+(day|days|hour|hours|hr|hrs|week|weeks)\s+from\s+now", desc)
        if from_now_match:
            amount = int(from_now_match.group(1))
            unit = from_now_match.group(2)
            if unit.startswith("day"):
                return now + timedelta(days=amount)
            elif unit.startswith(("hour", "hr")):
                return now + timedelta(hours=amount)
            elif unit.startswith(("week", "wk")):
                return now + timedelta(weeks=amount)

        # ISO date string: "2025-07-31" or "2025-07-31T10:00:00"
        for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(desc, fmt)
            except ValueError:
                continue

        # Month + day: "July 15", "March 31", "Jul 15"
        MONTHS = {
            "january": 1, "february": 2, "march": 3, "april": 4,
            "may": 5, "june": 6, "july": 7, "august": 8,
            "september": 9, "october": 10, "november": 11, "december": 12,
            "jan": 1, "feb": 2, "mar": 3, "apr": 4,
            "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9,
            "oct": 10, "nov": 11, "dec": 12,
        }

        # "July 15" or "Jul 15"
        month_day = re.match(r"([a-z]+)\s+(\d{1,2})", desc)
        if month_day:
            month_name = month_day.group(1)
            day = int(month_day.group(2))
            month_num = MONTHS.get(month_name)
            if month_num and 1 <= day <= 31:
                target = datetime(now.year, month_num, day, 9, 0)  # 9 AM default
                if target < now:
                    target = datetime(now.year + 1, month_num, day, 9, 0)
                return target

        # "15 July" or "15 Jul"
        day_month = re.match(r"(\d{1,2})\s+([a-z]+)", desc)
        if day_month:
            day = int(day_month.group(1))
            month_name = day_month.group(2)
            month_num = MONTHS.get(month_name)
            if month_num and 1 <= day <= 31:
                target = datetime(now.year, month_num, day, 9, 0)
                if target < now:
                    target = datetime(now.year + 1, month_num, day, 9, 0)
                return target

        # Could not parse
        logger.warning(f"[CreateReminder] Could not parse due date: '{description}'")
        return None

    async def _arun(
        self,
        title: str,
        message: str,
        due_description: str,
        document_type: Optional[str] = None,
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> str:
        return self._run(
            title=title,
            message=message,
            due_description=due_description,
            document_type=document_type,
            config=config,
            **kwargs,
        )


CreateReminder = CreateReminderTool()
