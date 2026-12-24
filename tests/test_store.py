from fb_publisher.store import DraftStore


def test_create_and_get_draft(tmp_path):
    store = DraftStore(str(tmp_path / "test.sqlite3"))
    draft_id = store.create("text", {"message": "Hello"})
    draft = store.get(draft_id)
    assert draft["status"] == "draft"
    assert draft["payload"]["message"] == "Hello"


def test_mark_published(tmp_path):
    store = DraftStore(str(tmp_path / "test.sqlite3"))
    draft_id = store.create("text", {"message": "Hello"})
    assert store.mark_published(draft_id, {"id": "123"})
    assert store.get(draft_id)["status"] == "published"
    assert not store.mark_published(draft_id, {"id": "456"})
