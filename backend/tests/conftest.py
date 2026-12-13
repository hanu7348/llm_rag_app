import os
import sys
from pathlib import Path
os.environ['JWT_SECRET'] = 'test-secret-not-for-production-0123456789abcdef'
os.environ['TEACHER_INVITE_CODE'] = 'teacher-test-invitation'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mongomock
import pytest
from fastapi.testclient import TestClient
from app.config import settings
from app.db import database, initialize
from app.main import app, attempts


@pytest.fixture
def db():
    value = mongomock.MongoClient(tz_aware=True).test_eduna
    initialize(value)
    return value


@pytest.fixture
def client(db, tmp_path, monkeypatch):
    monkeypatch.setattr(settings(), 'storage_dir', str(tmp_path))
    app.dependency_overrides[database] = lambda: db
    attempts.clear()
    instance = TestClient(app)
    yield instance
    instance.close()
    app.dependency_overrides.clear()


@pytest.fixture
def register(client):
    def create(role='student', email='student@sit.ac.in', usn='1SI23CS001', **kwargs):
        body = dict(name='Test Learner', email=email, password='GoodPassword123!', confirm_password='GoodPassword123!',
                    role=role, usn=usn, branch='CSE', semester=5, department='Computer Science', invite_code='teacher-test-invitation')
        body.update(kwargs)
        response = client.post('/api/auth/register', json=body)
        assert response.status_code == 201, response.text
        return response.json()
    return create
