import pytest

from model.publish import publish


def test_private_profile_is_never_published(tmp_path):
    with pytest.raises(ValueError, match="Refusing to publish private"):
        publish(tmp_path, "dejavu-private", "fake-token")


def test_missing_token_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Missing GitHub token"):
        publish(tmp_path, "python-basics", "")


def test_missing_checkpoint_is_rejected(tmp_path):
    with pytest.raises(FileNotFoundError, match="latest.pt"):
        publish(tmp_path, "python-basics", "fake-token")
