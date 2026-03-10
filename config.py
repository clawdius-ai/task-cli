"""Configuration management for Task CLI application."""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Config:
    """Application configuration with sensible defaults."""
    
    # Database settings
    db_path: Path = field(default_factory=lambda: Path.home() / ".task-cli" / "tasks.db")
    db_echo: bool = False
    
    # Authentication settings
    auth_file: Path = field(default_factory=lambda: Path.home() / ".task-cli" / "auth.json")
    session_timeout_hours: int = 24
    
    # Display settings
    date_format: str = "%Y-%m-%d %H:%M"
    default_priority: int = 1
    page_size: int = 20
    
    # Environment overrides
    debug: bool = False
    
    def __post_init__(self) -> None:
        """Apply environment variable overrides and ensure directories exist."""
        # Environment overrides
        if os.getenv("TASK_CLI_DB_PATH"):
            self.db_path = Path(os.getenv("TASK_CLI_DB_PATH"))
        if os.getenv("TASK_CLI_DEBUG"):
            self.debug = os.getenv("TASK_CLI_DEBUG", "").lower() in ("1", "true", "yes")
        if os.getenv("TASK_CLI_DB_ECHO"):
            self.db_echo = os.getenv("TASK_CLI_DB_ECHO", "").lower() in ("1", "true", "yes")
        
        # Ensure config directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.auth_file.parent.mkdir(parents=True, exist_ok=True)
    
    @property
    def database_url(self) -> str:
        """Get SQLAlchemy database URL."""
        return f"sqlite:///{self.db_path}"


# Global config instance
_config: Optional[Config] = None


def get_config() -> Config:
    """Get or create the global configuration instance."""
    global _config
    if _config is None:
        _config = Config()
    return _config


def set_config(config: Config) -> None:
    """Set the global configuration instance (useful for testing)."""
    global _config
    _config = config


def reset_config() -> None:
    """Reset the global configuration (useful for testing)."""
    global _config
    _config = None
