#!/usr/bin/env python3
"""Click-based CLI for Task Management application."""

import sys
from typing import Optional

import click
from tabulate import tabulate

from models import Task, Project, TaskStatus, TaskPriority
from database import init_db, get_session
from auth import get_auth, AuthError
from config import get_config
from utils import (
    parse_date, parse_tags, format_tags, validate_title, validate_priority,
    priority_to_str, status_to_str, format_task_row, get_table_headers,
    format_date, truncate_str
)


# Initialize database on import
init_db()


@click.group()
@click.version_option(version="1.0.0", prog_name="task-cli")
def cli():
    """Task Management CLI - Organize your tasks efficiently."""
    pass


# ============================================================================
# Authentication Commands
# ============================================================================

@cli.command()
@click.option("--username", "-u", prompt=True, help="Username")
@click.option("--password", "-p", prompt=True, hide_input=True, help="Password")
@click.option("--email", "-e", default=None, help="Email address (optional)")
def register(username: str, password: str, email: Optional[str]):
    """Register a new user account."""
    try:
        auth = get_auth()
        user = auth.register(username, password, email)
        click.secho(f"✅ Welcome, {user.username}! Account created and logged in.", fg="green")
    except AuthError as e:
        click.secho(f"❌ Registration failed: {e}", fg="red")
        sys.exit(1)


@cli.command()
@click.option("--username", "-u", prompt=True, help="Username")
@click.option("--password", "-p", prompt=True, hide_input=True, help="Password")
def login(username: str, password: str):
    """Log in to your account."""
    try:
        auth = get_auth()
        user = auth.login(username, password)
        click.secho(f"✅ Welcome back, {user.username}!", fg="green")
    except AuthError as e:
        click.secho(f"❌ Login failed: {e}", fg="red")
        sys.exit(1)


@cli.command()
def logout():
    """Log out of your account."""
    auth = get_auth()
    if auth.is_logged_in:
        username = auth.current_username
        auth.logout()
        click.secho(f"👋 Goodbye, {username}!", fg="yellow")
    else:
        click.echo("You're not logged in.")


@cli.command()
def whoami():
    """Show current logged-in user."""
    auth = get_auth()
    if auth.is_logged_in:
        click.echo(f"Logged in as: {auth.current_username}")
    else:
        click.echo("Not logged in.")


# ============================================================================
# Task Commands
# ============================================================================

@cli.command()
@click.argument("title")
@click.option("--description", "-d", default=None, help="Task description")
@click.option("--priority", "-p", type=int, default=2, help="Priority (1=low, 2=medium, 3=high, 4=urgent)")
@click.option("--due", default=None, help="Due date (YYYY-MM-DD, today, tomorrow, +3d)")
@click.option("--project", "-P", default=None, help="Project name or ID")
@click.option("--tags", "-t", default=None, help="Comma-separated tags")
def add(title: str, description: Optional[str], priority: int, due: Optional[str],
        project: Optional[str], tags: Optional[str]):
    """Add a new task."""
    try:
        auth = get_auth()
        user_id = auth.require_auth()
        
        # Validate inputs
        valid, msg = validate_title(title)
        if not valid:
            click.secho(f"❌ {msg}", fg="red")
            sys.exit(1)
        
        valid, msg = validate_priority(priority)
        if not valid:
            click.secho(f"❌ {msg}", fg="red")
            sys.exit(1)
        
        # Parse due date
        due_date = None
        if due:
            due_date = parse_date(due)
            if due_date is None:
                click.secho(f"❌ Invalid date format: {due}", fg="red")
                sys.exit(1)
        
        with get_session() as session:
            # Find or create project
            project_id = None
            if project:
                # Try to find by ID first
                if project.isdigit():
                    proj = session.query(Project).filter(
                        Project.id == int(project),
                        Project.owner_id == user_id
                    ).first()
                else:
                    proj = session.query(Project).filter(
                        Project.name == project,
                        Project.owner_id == user_id
                    ).first()
                
                if proj:
                    project_id = proj.id
                else:
                    # Create new project
                    proj = Project(name=project, owner_id=user_id)
                    session.add(proj)
                    session.flush()
                    project_id = proj.id
                    click.echo(f"📁 Created new project: {project}")
            
            # Create task
            task = Task(
                title=title.strip(),
                description=description,
                priority=priority,
                due_date=due_date,
                owner_id=user_id,
                project_id=project_id,
                tags=",".join(parse_tags(tags)) if tags else None,
            )
            session.add(task)
            session.flush()
            
            click.secho(f"✅ Task #{task.id} created: {task.title}", fg="green")
    
    except AuthError as e:
        click.secho(f"❌ {e}", fg="red")
        sys.exit(1)


@cli.command("list")
@click.option("--status", "-s", type=click.Choice(["pending", "in_progress", "completed", "cancelled", "all"]),
              default="pending", help="Filter by status")
@click.option("--priority", "-p", type=int, default=None, help="Filter by priority")
@click.option("--project", "-P", default=None, help="Filter by project name or ID")
@click.option("--tag", "-t", default=None, help="Filter by tag")
@click.option("--overdue", is_flag=True, help="Show only overdue tasks")
@click.option("--limit", "-n", type=int, default=None, help="Limit number of results")
def list_tasks(status: str, priority: Optional[int], project: Optional[str],
               tag: Optional[str], overdue: bool, limit: Optional[int]):
    """List tasks with optional filters."""
    try:
        auth = get_auth()
        user_id = auth.require_auth()
        
        with get_session() as session:
            query = session.query(Task).filter(Task.owner_id == user_id)
            
            # Apply filters
            if status != "all":
                query = query.filter(Task.status == TaskStatus(status))
            
            if priority:
                query = query.filter(Task.priority == priority)
            
            if project:
                if project.isdigit():
                    query = query.filter(Task.project_id == int(project))
                else:
                    query = query.join(Project).filter(Project.name.ilike(f"%{project}%"))
            
            if tag:
                query = query.filter(Task.tags.ilike(f"%{tag}%"))
            
            if overdue:
                from datetime import datetime
                query = query.filter(
                    Task.due_date < datetime.utcnow(),
                    Task.status != TaskStatus.COMPLETED
                )
            
            # Order by priority (desc) then due date
            query = query.order_by(Task.priority.desc(), Task.due_date.asc().nullslast())
            
            if limit:
                query = query.limit(limit)
            
            tasks = query.all()
            
            if not tasks:
                click.echo("No tasks found.")
                return
            
            # Format as table
            rows = [format_task_row(t) for t in tasks]
            headers = get_table_headers()
            
            click.echo(tabulate(rows, headers=headers, tablefmt="simple"))
            click.echo(f"\nTotal: {len(tasks)} task(s)")
    
    except AuthError as e:
        click.secho(f"❌ {e}", fg="red")
        sys.exit(1)


@cli.command()
@click.argument("task_id", type=int)
def complete(task_id: int):
    """Mark a task as completed."""
    try:
        auth = get_auth()
        user_id = auth.require_auth()
        
        with get_session() as session:
            task = session.query(Task).filter(
                Task.id == task_id,
                Task.owner_id == user_id
            ).first()
            
            if not task:
                click.secho(f"❌ Task #{task_id} not found", fg="red")
                sys.exit(1)
            
            if task.status == TaskStatus.COMPLETED:
                click.echo(f"Task #{task_id} is already completed.")
                return
            
            task.complete()
            click.secho(f"✅ Task #{task_id} marked as completed!", fg="green")
    
    except AuthError as e:
        click.secho(f"❌ {e}", fg="red")
        sys.exit(1)


@cli.command()
@click.argument("task_id", type=int)
@click.option("--force", "-f", is_flag=True, help="Skip confirmation")
def delete(task_id: int, force: bool):
    """Delete a task."""
    try:
        auth = get_auth()
        user_id = auth.require_auth()
        
        with get_session() as session:
            task = session.query(Task).filter(
                Task.id == task_id,
                Task.owner_id == user_id
            ).first()
            
            if not task:
                click.secho(f"❌ Task #{task_id} not found", fg="red")
                sys.exit(1)
            
            if not force:
                if not click.confirm(f"Delete task '{task.title}'?"):
                    click.echo("Cancelled.")
                    return
            
            session.delete(task)
            click.secho(f"🗑️  Task #{task_id} deleted.", fg="yellow")
    
    except AuthError as e:
        click.secho(f"❌ {e}", fg="red")
        sys.exit(1)


@cli.command()
@click.argument("query")
@click.option("--all", "search_all", is_flag=True, help="Search all tasks (including completed)")
def search(query: str, search_all: bool):
    """Search tasks by title or description."""
    try:
        auth = get_auth()
        user_id = auth.require_auth()
        
        with get_session() as session:
            q = session.query(Task).filter(Task.owner_id == user_id)
            
            # Search in title and description
            search_pattern = f"%{query}%"
            q = q.filter(
                (Task.title.ilike(search_pattern)) |
                (Task.description.ilike(search_pattern)) |
                (Task.tags.ilike(search_pattern))
            )
            
            if not search_all:
                q = q.filter(Task.status != TaskStatus.COMPLETED)
            
            q = q.order_by(Task.priority.desc(), Task.created_at.desc())
            tasks = q.all()
            
            if not tasks:
                click.echo(f"No tasks found matching '{query}'")
                return
            
            rows = [format_task_row(t) for t in tasks]
            headers = get_table_headers()
            
            click.echo(f"Search results for '{query}':\n")
            click.echo(tabulate(rows, headers=headers, tablefmt="simple"))
            click.echo(f"\nFound: {len(tasks)} task(s)")
    
    except AuthError as e:
        click.secho(f"❌ {e}", fg="red")
        sys.exit(1)


@cli.command()
@click.argument("task_id", type=int)
def show(task_id: int):
    """Show detailed information about a task."""
    try:
        auth = get_auth()
        user_id = auth.require_auth()
        
        with get_session() as session:
            task = session.query(Task).filter(
                Task.id == task_id,
                Task.owner_id == user_id
            ).first()
            
            if not task:
                click.secho(f"❌ Task #{task_id} not found", fg="red")
                sys.exit(1)
            
            click.echo(f"\n{'='*50}")
            click.echo(f"Task #{task.id}: {task.title}")
            click.echo(f"{'='*50}")
            click.echo(f"Status:      {status_to_str(task.status.value)}")
            click.echo(f"Priority:    {priority_to_str(task.priority)}")
            click.echo(f"Project:     {task.project.name if task.project else '-'}")
            click.echo(f"Tags:        {format_tags(task.tag_list)}")
            click.echo(f"Due Date:    {format_date(task.due_date)}")
            if task.is_overdue:
                click.secho("             ⚠️  OVERDUE!", fg="red")
            click.echo(f"Created:     {format_date(task.created_at)}")
            click.echo(f"Updated:     {format_date(task.updated_at)}")
            if task.completed_at:
                click.echo(f"Completed:   {format_date(task.completed_at)}")
            click.echo(f"\nDescription:")
            click.echo(task.description or "(no description)")
            click.echo()
    
    except AuthError as e:
        click.secho(f"❌ {e}", fg="red")
        sys.exit(1)


@cli.command()
@click.argument("task_id", type=int)
@click.option("--title", "-T", default=None, help="New title")
@click.option("--description", "-d", default=None, help="New description")
@click.option("--priority", "-p", type=int, default=None, help="New priority")
@click.option("--status", "-s", type=click.Choice(["pending", "in_progress", "completed", "cancelled"]),
              default=None, help="New status")
@click.option("--due", default=None, help="New due date")
@click.option("--tags", "-t", default=None, help="New tags (comma-separated)")
def edit(task_id: int, title: Optional[str], description: Optional[str],
         priority: Optional[int], status: Optional[str], due: Optional[str],
         tags: Optional[str]):
    """Edit an existing task."""
    try:
        auth = get_auth()
        user_id = auth.require_auth()
        
        with get_session() as session:
            task = session.query(Task).filter(
                Task.id == task_id,
                Task.owner_id == user_id
            ).first()
            
            if not task:
                click.secho(f"❌ Task #{task_id} not found", fg="red")
                sys.exit(1)
            
            updated = False
            
            if title:
                valid, msg = validate_title(title)
                if not valid:
                    click.secho(f"❌ {msg}", fg="red")
                    sys.exit(1)
                task.title = title.strip()
                updated = True
            
            if description is not None:
                task.description = description
                updated = True
            
            if priority is not None:
                valid, msg = validate_priority(priority)
                if not valid:
                    click.secho(f"❌ {msg}", fg="red")
                    sys.exit(1)
                task.priority = priority
                updated = True
            
            if status:
                task.status = TaskStatus(status)
                if status == "completed":
                    task.complete()
                updated = True
            
            if due:
                due_date = parse_date(due)
                if due_date is None:
                    click.secho(f"❌ Invalid date format: {due}", fg="red")
                    sys.exit(1)
                task.due_date = due_date
                updated = True
            
            if tags is not None:
                task.tags = ",".join(parse_tags(tags)) if tags else None
                updated = True
            
            if updated:
                click.secho(f"✅ Task #{task_id} updated.", fg="green")
            else:
                click.echo("No changes specified.")
    
    except AuthError as e:
        click.secho(f"❌ {e}", fg="red")
        sys.exit(1)


# ============================================================================
# Project Commands
# ============================================================================

@cli.group()
def project():
    """Manage projects."""
    pass


@project.command("list")
def list_projects():
    """List all projects."""
    try:
        auth = get_auth()
        user_id = auth.require_auth()
        
        with get_session() as session:
            projects = session.query(Project).filter(
                Project.owner_id == user_id,
                Project.is_archived == False
            ).order_by(Project.name).all()
            
            if not projects:
                click.echo("No projects found. Create one with 'task project create <name>'")
                return
            
            rows = []
            for p in projects:
                task_count = len([t for t in p.tasks if t.status != TaskStatus.COMPLETED])
                rows.append([
                    p.id,
                    p.name,
                    truncate_str(p.description or "-", 30),
                    task_count,
                    format_date(p.created_at, include_time=False)
                ])
            
            headers = ["ID", "Name", "Description", "Active Tasks", "Created"]
            click.echo(tabulate(rows, headers=headers, tablefmt="simple"))
    
    except AuthError as e:
        click.secho(f"❌ {e}", fg="red")
        sys.exit(1)


@project.command("create")
@click.argument("name")
@click.option("--description", "-d", default=None, help="Project description")
def create_project(name: str, description: Optional[str]):
    """Create a new project."""
    try:
        auth = get_auth()
        user_id = auth.require_auth()
        
        with get_session() as session:
            existing = session.query(Project).filter(
                Project.name == name,
                Project.owner_id == user_id
            ).first()
            
            if existing:
                click.secho(f"❌ Project '{name}' already exists", fg="red")
                sys.exit(1)
            
            project = Project(name=name, description=description, owner_id=user_id)
            session.add(project)
            session.flush()
            
            click.secho(f"✅ Project '{name}' created (ID: {project.id})", fg="green")
    
    except AuthError as e:
        click.secho(f"❌ {e}", fg="red")
        sys.exit(1)


def main():
    """Entry point for the CLI."""
    cli()


if __name__ == "__main__":
    main()
