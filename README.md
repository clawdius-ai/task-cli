# Task Management CLI

A command-line task management application built with Python, Click, and SQLAlchemy.

## Features

- User authentication (register, login, logout)
- Task management (add, list, complete, delete, edit, search)
- Project organization
- Priority levels (low, medium, high, urgent)
- Due date tracking with overdue detection
- Tag support
- SQLite database storage

## Installation

```bash
# Clone or download the project
cd task-cli

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Quick Start

```bash
# Register a new account
python cli.py register -u myuser -p mypassword

# Add your first task
python cli.py add "Buy groceries"

# List all tasks
python cli.py list

# Complete a task
python cli.py complete 1
```

## Usage

### Authentication

```bash
# Register new user
task register -u USERNAME -p PASSWORD [-e EMAIL]

# Login
task login -u USERNAME -p PASSWORD

# Logout
task logout

# Check current user
task whoami
```

### Task Management

```bash
# Add a task
task add "Task title"
task add "Important task" -p 3 --due tomorrow -t "work,urgent"
task add "Project task" -P "My Project" -d "Description here"

# List tasks
task list                      # Show pending tasks
task list -s all               # Show all tasks
task list -s completed         # Show completed tasks
task list -p 3                 # Filter by priority
task list -P "Project Name"    # Filter by project
task list --overdue            # Show overdue tasks

# View task details
task show 1

# Edit a task
task edit 1 -T "New title" -p 4 --due "+3d"

# Complete a task
task complete 1

# Delete a task
task delete 1        # With confirmation
task delete 1 -f     # Force delete

# Search tasks
task search "keyword"
task search "keyword" --all    # Include completed
```

### Project Management

```bash
# Create a project
task project create "Project Name" -d "Description"

# List projects
task project list
```

### Priority Levels

| Level | Value | Description |
|-------|-------|-------------|
| Low | 1 | Non-urgent tasks |
| Medium | 2 | Normal priority (default) |
| High | 3 | Important tasks |
| Urgent | 4 | Critical tasks |

### Due Date Formats

- `YYYY-MM-DD` - Specific date
- `YYYY-MM-DD HH:MM` - Date with time
- `today` - End of today
- `tomorrow` - End of tomorrow
- `+Nd` - N days from now (e.g., `+3d`)
- `next week` - 7 days from now
- `next month` - 30 days from now

## Configuration

Environment variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `TASK_CLI_DB_PATH` | Database file path | `~/.task-cli/tasks.db` |
| `TASK_CLI_DEBUG` | Enable debug mode | `false` |
| `TASK_CLI_DB_ECHO` | Echo SQL queries | `false` |

## Project Structure

```
task-cli/
├── cli.py           # Click CLI commands
├── models.py        # SQLAlchemy models (Task, Project, User)
├── database.py      # Database connection management
├── auth.py          # User authentication
├── config.py        # Configuration management
├── utils.py         # Helper functions
├── requirements.txt # Dependencies
├── README.md        # This file
└── tests/
    ├── test_models.py  # Model unit tests
    └── test_cli.py     # CLI integration tests
```

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=term-missing

# Run specific test file
pytest tests/test_models.py
pytest tests/test_cli.py

# Run specific test
pytest tests/test_cli.py::TestTaskCommands::test_add_task_simple
```

## Development

```bash
# Install dev dependencies
pip install -r requirements.txt

# Format code
black .

# Type checking
mypy .

# Linting
ruff check .
```

## License

MIT
