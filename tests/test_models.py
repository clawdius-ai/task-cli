"""Unit tests for Task CLI models."""

import pytest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, User, Project, Task, TaskStatus, TaskPriority


@pytest.fixture
def db_session():
    """Create an in-memory database session for testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture
def sample_user(db_session):
    """Create a sample user for testing."""
    user = User(
        username="testuser",
        password_hash="fakehash$abc123",
        email="test@example.com"
    )
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture
def sample_project(db_session, sample_user):
    """Create a sample project for testing."""
    project = Project(
        name="Test Project",
        description="A test project",
        owner_id=sample_user.id
    )
    db_session.add(project)
    db_session.commit()
    return project


@pytest.fixture
def sample_task(db_session, sample_user, sample_project):
    """Create a sample task for testing."""
    task = Task(
        title="Test Task",
        description="A test task description",
        priority=TaskPriority.MEDIUM.value,
        owner_id=sample_user.id,
        project_id=sample_project.id,
        tags="test,sample"
    )
    db_session.add(task)
    db_session.commit()
    return task


class TestUserModel:
    """Tests for the User model."""
    
    def test_create_user(self, db_session):
        """Test creating a new user."""
        user = User(
            username="newuser",
            password_hash="hash$value",
            email="new@example.com"
        )
        db_session.add(user)
        db_session.commit()
        
        assert user.id is not None
        assert user.username == "newuser"
        assert user.is_active is True
        assert user.created_at is not None
    
    def test_user_repr(self, sample_user):
        """Test user string representation."""
        assert "testuser" in repr(sample_user)
        assert str(sample_user.id) in repr(sample_user)
    
    def test_user_to_dict(self, sample_user):
        """Test user to_dict method."""
        data = sample_user.to_dict()
        
        assert data["username"] == "testuser"
        assert data["email"] == "test@example.com"
        assert data["is_active"] is True
        assert "password_hash" not in data  # Should not expose password
    
    def test_unique_username(self, db_session, sample_user):
        """Test that usernames must be unique."""
        duplicate = User(
            username="testuser",  # Same as sample_user
            password_hash="different$hash"
        )
        db_session.add(duplicate)
        
        with pytest.raises(Exception):  # IntegrityError
            db_session.commit()
    
    def test_unique_email(self, db_session, sample_user):
        """Test that emails must be unique."""
        duplicate = User(
            username="different",
            password_hash="hash$value",
            email="test@example.com"  # Same as sample_user
        )
        db_session.add(duplicate)
        
        with pytest.raises(Exception):  # IntegrityError
            db_session.commit()


class TestProjectModel:
    """Tests for the Project model."""
    
    def test_create_project(self, db_session, sample_user):
        """Test creating a new project."""
        project = Project(
            name="New Project",
            description="Description here",
            owner_id=sample_user.id
        )
        db_session.add(project)
        db_session.commit()
        
        assert project.id is not None
        assert project.name == "New Project"
        assert project.is_archived is False
        assert project.owner_id == sample_user.id
    
    def test_project_repr(self, sample_project):
        """Test project string representation."""
        assert "Test Project" in repr(sample_project)
    
    def test_project_to_dict(self, sample_project):
        """Test project to_dict method."""
        data = sample_project.to_dict()
        
        assert data["name"] == "Test Project"
        assert data["description"] == "A test project"
        assert data["is_archived"] is False
        assert "task_count" in data
    
    def test_project_user_relationship(self, db_session, sample_user, sample_project):
        """Test project-user relationship."""
        assert sample_project.owner == sample_user
        assert sample_project in sample_user.projects
    
    def test_cascade_delete_user(self, db_session, sample_user, sample_project):
        """Test that deleting user cascades to projects."""
        user_id = sample_user.id
        db_session.delete(sample_user)
        db_session.commit()
        
        # Project should be deleted
        project = db_session.query(Project).filter(Project.owner_id == user_id).first()
        assert project is None


class TestTaskModel:
    """Tests for the Task model."""
    
    def test_create_task(self, db_session, sample_user):
        """Test creating a new task."""
        task = Task(
            title="New Task",
            description="Task description",
            priority=TaskPriority.HIGH.value,
            owner_id=sample_user.id
        )
        db_session.add(task)
        db_session.commit()
        
        assert task.id is not None
        assert task.title == "New Task"
        assert task.status == TaskStatus.PENDING
        assert task.priority == 3
    
    def test_task_repr(self, sample_task):
        """Test task string representation."""
        assert "Test Task" in repr(sample_task)
        assert "pending" in repr(sample_task)
    
    def test_task_to_dict(self, sample_task):
        """Test task to_dict method."""
        data = sample_task.to_dict()
        
        assert data["title"] == "Test Task"
        assert data["status"] == "pending"
        assert data["priority"] == TaskPriority.MEDIUM.value
        assert data["tags"] == ["test", "sample"]
    
    def test_task_complete(self, db_session, sample_task):
        """Test marking a task as complete."""
        assert sample_task.status == TaskStatus.PENDING
        assert sample_task.completed_at is None
        
        sample_task.complete()
        db_session.commit()
        
        assert sample_task.status == TaskStatus.COMPLETED
        assert sample_task.completed_at is not None
    
    def test_task_is_overdue(self, db_session, sample_user):
        """Test overdue detection."""
        # Task due yesterday
        overdue_task = Task(
            title="Overdue Task",
            owner_id=sample_user.id,
            due_date=datetime.utcnow() - timedelta(days=1)
        )
        db_session.add(overdue_task)
        db_session.commit()
        
        assert overdue_task.is_overdue is True
        
        # Completed task should not be overdue
        overdue_task.complete()
        assert overdue_task.is_overdue is False
    
    def test_task_not_overdue(self, db_session, sample_user):
        """Test task that is not overdue."""
        # Task due tomorrow
        future_task = Task(
            title="Future Task",
            owner_id=sample_user.id,
            due_date=datetime.utcnow() + timedelta(days=1)
        )
        db_session.add(future_task)
        db_session.commit()
        
        assert future_task.is_overdue is False
    
    def test_task_tag_list_property(self, sample_task):
        """Test tag_list property getter."""
        tags = sample_task.tag_list
        assert tags == ["test", "sample"]
    
    def test_task_tag_list_setter(self, db_session, sample_task):
        """Test tag_list property setter."""
        sample_task.tag_list = ["new", "tags", "here"]
        db_session.commit()
        
        assert sample_task.tags == "new,tags,here"
        assert sample_task.tag_list == ["new", "tags", "here"]
    
    def test_task_empty_tags(self, db_session, sample_user):
        """Test task with no tags."""
        task = Task(
            title="No Tags Task",
            owner_id=sample_user.id,
            tags=None
        )
        db_session.add(task)
        db_session.commit()
        
        assert task.tag_list == []
    
    def test_task_project_relationship(self, sample_task, sample_project):
        """Test task-project relationship."""
        assert sample_task.project == sample_project
        assert sample_task in sample_project.tasks
    
    def test_task_user_relationship(self, sample_task, sample_user):
        """Test task-user relationship."""
        assert sample_task.owner == sample_user
        assert sample_task in sample_user.tasks
    
    def test_cascade_delete_project(self, db_session, sample_project, sample_task):
        """Test that deleting project cascades to tasks."""
        project_id = sample_project.id
        db_session.delete(sample_project)
        db_session.commit()
        
        # Task should be deleted
        task = db_session.query(Task).filter(Task.project_id == project_id).first()
        assert task is None


class TestTaskStatus:
    """Tests for TaskStatus enum."""
    
    def test_status_values(self):
        """Test all status values exist."""
        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.IN_PROGRESS.value == "in_progress"
        assert TaskStatus.COMPLETED.value == "completed"
        assert TaskStatus.CANCELLED.value == "cancelled"
    
    def test_status_from_string(self):
        """Test creating status from string."""
        status = TaskStatus("pending")
        assert status == TaskStatus.PENDING


class TestTaskPriority:
    """Tests for TaskPriority enum."""
    
    def test_priority_values(self):
        """Test all priority values."""
        assert TaskPriority.LOW.value == 1
        assert TaskPriority.MEDIUM.value == 2
        assert TaskPriority.HIGH.value == 3
        assert TaskPriority.URGENT.value == 4
    
    def test_priority_ordering(self):
        """Test priority ordering."""
        assert TaskPriority.LOW.value < TaskPriority.MEDIUM.value
        assert TaskPriority.MEDIUM.value < TaskPriority.HIGH.value
        assert TaskPriority.HIGH.value < TaskPriority.URGENT.value
