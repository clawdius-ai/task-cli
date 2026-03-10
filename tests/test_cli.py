"""Integration tests for Task CLI commands."""

import pytest
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from click.testing import CliRunner

from cli import cli
from models import Base, User, Task, Project
from database import DatabaseManager, set_db, reset_db
from auth import reset_auth, hash_password
from config import Config, set_config, reset_config


@pytest.fixture(autouse=True)
def isolated_environment():
    """Create an isolated environment for each test."""
    with TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Create isolated config
        config = Config(
            db_path=tmpdir / "test.db",
            auth_file=tmpdir / "auth.json"
        )
        set_config(config)
        
        # Create isolated database
        db = DatabaseManager(config)
        db.create_tables()
        set_db(db)
        
        # Reset auth manager
        reset_auth()
        
        yield tmpdir
        
        # Cleanup
        reset_db()
        reset_config()
        reset_auth()


@pytest.fixture
def runner():
    """Create a CLI test runner."""
    return CliRunner()


@pytest.fixture
def registered_user(runner):
    """Register and return a test user."""
    result = runner.invoke(cli, [
        "register",
        "-u", "testuser",
        "-p", "password123"
    ])
    assert result.exit_code == 0
    return "testuser"


class TestAuthCommands:
    """Tests for authentication commands."""
    
    def test_register_success(self, runner):
        """Test successful user registration."""
        result = runner.invoke(cli, [
            "register",
            "-u", "newuser",
            "-p", "securepass123"
        ])
        
        assert result.exit_code == 0
        assert "Welcome" in result.output
        assert "newuser" in result.output
    
    def test_register_with_email(self, runner):
        """Test registration with email."""
        result = runner.invoke(cli, [
            "register",
            "-u", "emailuser",
            "-p", "password123",
            "-e", "user@example.com"
        ])
        
        assert result.exit_code == 0
        assert "Welcome" in result.output
    
    def test_register_duplicate_username(self, runner, registered_user):
        """Test registration with duplicate username fails."""
        result = runner.invoke(cli, [
            "register",
            "-u", "testuser",  # Already exists
            "-p", "different123"
        ])
        
        assert result.exit_code == 1
        assert "already taken" in result.output
    
    def test_register_short_password(self, runner):
        """Test registration with short password fails."""
        result = runner.invoke(cli, [
            "register",
            "-u", "shortpass",
            "-p", "123"  # Too short
        ])
        
        assert result.exit_code == 1
        assert "at least 6 characters" in result.output
    
    def test_login_success(self, runner, registered_user):
        """Test successful login."""
        # Logout first
        runner.invoke(cli, ["logout"])
        
        result = runner.invoke(cli, [
            "login",
            "-u", "testuser",
            "-p", "password123"
        ])
        
        assert result.exit_code == 0
        assert "Welcome back" in result.output
    
    def test_login_wrong_password(self, runner, registered_user):
        """Test login with wrong password fails."""
        runner.invoke(cli, ["logout"])
        
        result = runner.invoke(cli, [
            "login",
            "-u", "testuser",
            "-p", "wrongpassword"
        ])
        
        assert result.exit_code == 1
        assert "Invalid" in result.output
    
    def test_login_nonexistent_user(self, runner):
        """Test login with nonexistent user fails."""
        result = runner.invoke(cli, [
            "login",
            "-u", "nobody",
            "-p", "password123"
        ])
        
        assert result.exit_code == 1
        assert "Invalid" in result.output
    
    def test_logout(self, runner, registered_user):
        """Test logout."""
        result = runner.invoke(cli, ["logout"])
        
        assert result.exit_code == 0
        assert "Goodbye" in result.output
    
    def test_whoami_logged_in(self, runner, registered_user):
        """Test whoami when logged in."""
        result = runner.invoke(cli, ["whoami"])
        
        assert result.exit_code == 0
        assert "testuser" in result.output
    
    def test_whoami_not_logged_in(self, runner):
        """Test whoami when not logged in."""
        result = runner.invoke(cli, ["whoami"])
        
        assert result.exit_code == 0
        assert "Not logged in" in result.output


class TestTaskCommands:
    """Tests for task management commands."""
    
    def test_add_task_simple(self, runner, registered_user):
        """Test adding a simple task."""
        result = runner.invoke(cli, ["add", "Buy groceries"])
        
        assert result.exit_code == 0
        assert "created" in result.output
        assert "Buy groceries" in result.output
    
    def test_add_task_with_options(self, runner, registered_user):
        """Test adding a task with all options."""
        result = runner.invoke(cli, [
            "add", "Important task",
            "-d", "This is the description",
            "-p", "3",
            "--due", "tomorrow",
            "-t", "work,urgent"
        ])
        
        assert result.exit_code == 0
        assert "created" in result.output
    
    def test_add_task_with_project(self, runner, registered_user):
        """Test adding a task with a new project."""
        result = runner.invoke(cli, [
            "add", "Project task",
            "-P", "New Project"
        ])
        
        assert result.exit_code == 0
        assert "Created new project" in result.output
    
    def test_add_task_not_logged_in(self, runner):
        """Test adding task when not logged in fails."""
        result = runner.invoke(cli, ["add", "Some task"])
        
        assert result.exit_code == 1
        assert "log in" in result.output.lower()
    
    def test_add_task_invalid_priority(self, runner, registered_user):
        """Test adding task with invalid priority fails."""
        result = runner.invoke(cli, [
            "add", "Bad priority",
            "-p", "5"  # Invalid
        ])
        
        assert result.exit_code == 1
        assert "Priority" in result.output
    
    def test_list_tasks_empty(self, runner, registered_user):
        """Test listing tasks when none exist."""
        result = runner.invoke(cli, ["list"])
        
        assert result.exit_code == 0
        assert "No tasks found" in result.output
    
    def test_list_tasks(self, runner, registered_user):
        """Test listing tasks."""
        # Add some tasks
        runner.invoke(cli, ["add", "Task 1"])
        runner.invoke(cli, ["add", "Task 2", "-p", "3"])
        
        result = runner.invoke(cli, ["list"])
        
        assert result.exit_code == 0
        assert "Task 1" in result.output
        assert "Task 2" in result.output
        assert "Total: 2" in result.output
    
    def test_list_tasks_filter_status(self, runner, registered_user):
        """Test listing tasks filtered by status."""
        runner.invoke(cli, ["add", "Pending task"])
        runner.invoke(cli, ["add", "Another task"])
        runner.invoke(cli, ["complete", "1"])
        
        # List only pending
        result = runner.invoke(cli, ["list", "-s", "pending"])
        assert "Another task" in result.output
        assert "Total: 1" in result.output
        
        # List completed
        result = runner.invoke(cli, ["list", "-s", "completed"])
        assert "Pending task" in result.output
    
    def test_complete_task(self, runner, registered_user):
        """Test completing a task."""
        runner.invoke(cli, ["add", "Task to complete"])
        
        result = runner.invoke(cli, ["complete", "1"])
        
        assert result.exit_code == 0
        assert "completed" in result.output.lower()
    
    def test_complete_nonexistent_task(self, runner, registered_user):
        """Test completing nonexistent task fails."""
        result = runner.invoke(cli, ["complete", "999"])
        
        assert result.exit_code == 1
        assert "not found" in result.output
    
    def test_delete_task(self, runner, registered_user):
        """Test deleting a task."""
        runner.invoke(cli, ["add", "Task to delete"])
        
        result = runner.invoke(cli, ["delete", "1", "-f"])
        
        assert result.exit_code == 0
        assert "deleted" in result.output.lower()
    
    def test_delete_task_with_confirmation(self, runner, registered_user):
        """Test deleting a task with confirmation prompt."""
        runner.invoke(cli, ["add", "Task to delete"])
        
        # Decline deletion
        result = runner.invoke(cli, ["delete", "1"], input="n\n")
        assert "Cancelled" in result.output
        
        # Confirm deletion
        result = runner.invoke(cli, ["delete", "1"], input="y\n")
        assert "deleted" in result.output.lower()
    
    def test_search_tasks(self, runner, registered_user):
        """Test searching tasks."""
        runner.invoke(cli, ["add", "Buy milk"])
        runner.invoke(cli, ["add", "Buy bread"])
        runner.invoke(cli, ["add", "Call mom"])
        
        result = runner.invoke(cli, ["search", "buy"])
        
        assert result.exit_code == 0
        assert "Buy milk" in result.output
        assert "Buy bread" in result.output
        assert "Call mom" not in result.output
        assert "Found: 2" in result.output
    
    def test_search_no_results(self, runner, registered_user):
        """Test search with no results."""
        runner.invoke(cli, ["add", "Some task"])
        
        result = runner.invoke(cli, ["search", "nonexistent"])
        
        assert result.exit_code == 0
        assert "No tasks found" in result.output
    
    def test_show_task(self, runner, registered_user):
        """Test showing task details."""
        runner.invoke(cli, [
            "add", "Detailed task",
            "-d", "This is a detailed description",
            "-p", "3",
            "-t", "important,work"
        ])
        
        result = runner.invoke(cli, ["show", "1"])
        
        assert result.exit_code == 0
        assert "Detailed task" in result.output
        assert "detailed description" in result.output
        assert "High" in result.output
        assert "important" in result.output
    
    def test_edit_task(self, runner, registered_user):
        """Test editing a task."""
        runner.invoke(cli, ["add", "Original title"])
        
        result = runner.invoke(cli, [
            "edit", "1",
            "-T", "Updated title",
            "-p", "4"
        ])
        
        assert result.exit_code == 0
        assert "updated" in result.output.lower()
        
        # Verify changes
        result = runner.invoke(cli, ["show", "1"])
        assert "Updated title" in result.output
        assert "Urgent" in result.output


class TestProjectCommands:
    """Tests for project management commands."""
    
    def test_create_project(self, runner, registered_user):
        """Test creating a project."""
        result = runner.invoke(cli, [
            "project", "create", "My Project",
            "-d", "Project description"
        ])
        
        assert result.exit_code == 0
        assert "created" in result.output.lower()
        assert "My Project" in result.output
    
    def test_create_duplicate_project(self, runner, registered_user):
        """Test creating duplicate project fails."""
        runner.invoke(cli, ["project", "create", "Duplicate"])
        
        result = runner.invoke(cli, ["project", "create", "Duplicate"])
        
        assert result.exit_code == 1
        assert "already exists" in result.output
    
    def test_list_projects_empty(self, runner, registered_user):
        """Test listing projects when none exist."""
        result = runner.invoke(cli, ["project", "list"])
        
        assert result.exit_code == 0
        assert "No projects found" in result.output
    
    def test_list_projects(self, runner, registered_user):
        """Test listing projects."""
        runner.invoke(cli, ["project", "create", "Project A"])
        runner.invoke(cli, ["project", "create", "Project B"])
        
        result = runner.invoke(cli, ["project", "list"])
        
        assert result.exit_code == 0
        assert "Project A" in result.output
        assert "Project B" in result.output


class TestEdgeCases:
    """Tests for edge cases and error handling."""
    
    def test_empty_title(self, runner, registered_user):
        """Test adding task with empty title fails."""
        result = runner.invoke(cli, ["add", ""])
        
        assert result.exit_code == 1
        assert "empty" in result.output.lower()
    
    def test_invalid_date_format(self, runner, registered_user):
        """Test adding task with invalid date fails."""
        result = runner.invoke(cli, [
            "add", "Task",
            "--due", "not-a-date"
        ])
        
        assert result.exit_code == 1
        assert "Invalid date" in result.output
    
    def test_relative_dates(self, runner, registered_user):
        """Test relative date parsing."""
        # Today
        result = runner.invoke(cli, ["add", "Today task", "--due", "today"])
        assert result.exit_code == 0
        
        # Tomorrow
        result = runner.invoke(cli, ["add", "Tomorrow task", "--due", "tomorrow"])
        assert result.exit_code == 0
        
        # +3d format
        result = runner.invoke(cli, ["add", "Future task", "--due", "+3d"])
        assert result.exit_code == 0
    
    def test_version_flag(self, runner):
        """Test --version flag."""
        result = runner.invoke(cli, ["--version"])
        
        assert result.exit_code == 0
        assert "1.0.0" in result.output
