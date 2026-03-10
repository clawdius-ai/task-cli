"""Helper functions for date formatting, validation, and display."""

import re
from datetime import datetime, timedelta
from typing import Optional, List, Any, Tuple

from config import get_config


def format_date(dt: Optional[datetime], include_time: bool = True) -> str:
    """
    Format a datetime object for display.
    
    Args:
        dt: Datetime to format, or None.
        include_time: Whether to include time in output.
    
    Returns:
        Formatted date string, or "-" if dt is None.
    """
    if dt is None:
        return "-"
    
    config = get_config()
    if include_time:
        return dt.strftime(config.date_format)
    return dt.strftime("%Y-%m-%d")


def parse_date(date_str: str) -> Optional[datetime]:
    """
    Parse a date string into a datetime object.
    
    Supports multiple formats:
    - YYYY-MM-DD
    - YYYY-MM-DD HH:MM
    - today, tomorrow, yesterday
    - +Nd (N days from now)
    - next week, next month
    
    Args:
        date_str: Date string to parse.
    
    Returns:
        Parsed datetime, or None if parsing fails.
    """
    date_str = date_str.strip().lower()
    now = datetime.utcnow()
    
    # Relative dates
    if date_str == "today":
        return now.replace(hour=23, minute=59, second=59, microsecond=0)
    elif date_str == "tomorrow":
        return (now + timedelta(days=1)).replace(hour=23, minute=59, second=59, microsecond=0)
    elif date_str == "yesterday":
        return (now - timedelta(days=1)).replace(hour=23, minute=59, second=59, microsecond=0)
    elif date_str == "next week":
        return (now + timedelta(weeks=1)).replace(hour=23, minute=59, second=59, microsecond=0)
    elif date_str == "next month":
        return (now + timedelta(days=30)).replace(hour=23, minute=59, second=59, microsecond=0)
    
    # +Nd format (e.g., +3d for 3 days from now)
    match = re.match(r"^\+(\d+)d$", date_str)
    if match:
        days = int(match.group(1))
        return (now + timedelta(days=days)).replace(hour=23, minute=59, second=59, microsecond=0)
    
    # Standard date formats
    formats = [
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%m/%d/%Y",
    ]
    
    for fmt in formats:
        try:
            parsed = datetime.strptime(date_str, fmt)
            # If no time specified, set to end of day
            if fmt == "%Y-%m-%d" or fmt == "%d/%m/%Y" or fmt == "%m/%d/%Y":
                parsed = parsed.replace(hour=23, minute=59, second=59)
            return parsed
        except ValueError:
            continue
    
    return None


def validate_title(title: str) -> Tuple[bool, str]:
    """
    Validate a task title.
    
    Args:
        title: Title to validate.
    
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not title or not title.strip():
        return False, "Title cannot be empty"
    
    title = title.strip()
    if len(title) < 3:
        return False, "Title must be at least 3 characters"
    if len(title) > 200:
        return False, "Title cannot exceed 200 characters"
    
    return True, ""


def validate_priority(priority: int) -> Tuple[bool, str]:
    """
    Validate a priority value.
    
    Args:
        priority: Priority value to validate.
    
    Returns:
        Tuple of (is_valid, error_message).
    """
    if priority < 1 or priority > 4:
        return False, "Priority must be between 1 (low) and 4 (urgent)"
    return True, ""


def validate_username(username: str) -> Tuple[bool, str]:
    """
    Validate a username.
    
    Args:
        username: Username to validate.
    
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not username or not username.strip():
        return False, "Username cannot be empty"
    
    username = username.strip()
    if len(username) < 3:
        return False, "Username must be at least 3 characters"
    if len(username) > 50:
        return False, "Username cannot exceed 50 characters"
    if not re.match(r"^[a-zA-Z0-9_-]+$", username):
        return False, "Username can only contain letters, numbers, underscores, and hyphens"
    
    return True, ""


def validate_password(password: str) -> Tuple[bool, str]:
    """
    Validate a password.
    
    Args:
        password: Password to validate.
    
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not password:
        return False, "Password cannot be empty"
    if len(password) < 6:
        return False, "Password must be at least 6 characters"
    if len(password) > 128:
        return False, "Password cannot exceed 128 characters"
    
    return True, ""


def parse_tags(tags_str: str) -> List[str]:
    """
    Parse a comma-separated tags string into a list.
    
    Args:
        tags_str: Comma-separated tags.
    
    Returns:
        List of cleaned tag strings.
    """
    if not tags_str:
        return []
    
    tags = [t.strip().lower() for t in tags_str.split(",")]
    return [t for t in tags if t]  # Remove empty strings


def format_tags(tags: List[str]) -> str:
    """
    Format a list of tags for display.
    
    Args:
        tags: List of tags.
    
    Returns:
        Formatted string, or "-" if no tags.
    """
    if not tags:
        return "-"
    return ", ".join(tags)


def priority_to_str(priority: int) -> str:
    """
    Convert priority number to human-readable string.
    
    Args:
        priority: Priority value (1-4).
    
    Returns:
        Priority name with emoji indicator.
    """
    priorities = {
        1: "⬇️  Low",
        2: "➡️  Medium",
        3: "⬆️  High",
        4: "🔥 Urgent",
    }
    return priorities.get(priority, f"Unknown ({priority})")


def status_to_str(status: str) -> str:
    """
    Convert status to human-readable string with emoji.
    
    Args:
        status: Status value.
    
    Returns:
        Status name with emoji indicator.
    """
    statuses = {
        "pending": "⏳ Pending",
        "in_progress": "🔄 In Progress",
        "completed": "✅ Completed",
        "cancelled": "❌ Cancelled",
    }
    return statuses.get(status, status)


def truncate_str(s: str, max_length: int = 50) -> str:
    """
    Truncate a string to a maximum length.
    
    Args:
        s: String to truncate.
        max_length: Maximum length.
    
    Returns:
        Truncated string with ellipsis if needed.
    """
    if not s:
        return ""
    if len(s) <= max_length:
        return s
    return s[:max_length - 3] + "..."


def format_task_row(task: Any, show_project: bool = True) -> List[str]:
    """
    Format a task for table display.
    
    Args:
        task: Task object or dict.
        show_project: Whether to include project column.
    
    Returns:
        List of formatted column values.
    """
    if hasattr(task, "to_dict"):
        task = task.to_dict()
    
    row = [
        str(task["id"]),
        truncate_str(task["title"], 40),
        status_to_str(task["status"]),
        priority_to_str(task["priority"]),
    ]
    
    if show_project:
        row.append(task.get("project_name") or "-")
    
    # Due date with overdue indicator
    due = task.get("due_date")
    if due:
        due_str = due[:10] if isinstance(due, str) else format_date(due, include_time=False)
        if task.get("is_overdue"):
            due_str = f"⚠️  {due_str}"
        row.append(due_str)
    else:
        row.append("-")
    
    return row


def get_table_headers(show_project: bool = True) -> List[str]:
    """
    Get table headers for task listing.
    
    Args:
        show_project: Whether to include project column.
    
    Returns:
        List of header strings.
    """
    headers = ["ID", "Title", "Status", "Priority"]
    if show_project:
        headers.append("Project")
    headers.append("Due Date")
    return headers


def confirm_action(message: str) -> bool:
    """
    Ask user for confirmation.
    
    Args:
        message: Confirmation message to display.
    
    Returns:
        True if user confirms, False otherwise.
    """
    response = input(f"{message} [y/N]: ").strip().lower()
    return response in ("y", "yes")
