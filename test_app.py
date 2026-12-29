import os

os.environ["DATABASE"] = "test.db"

from app import app, can_access


def test_private_room_access():
    assert can_access("asha", "dm:asha:ravi")
    assert not can_access("meena", "dm:asha:ravi")


def test_chat_requires_login():
    response = app.test_client().get("/")
    assert response.status_code == 302
