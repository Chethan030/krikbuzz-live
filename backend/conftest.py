import pytest


@pytest.fixture(autouse=True)
def _no_background_commentary(settings):
    """Tests that advance balls should not start the commentary worker thread; ai tests turn it on."""
    settings.COMMENTARY_ENABLED = False


@pytest.fixture(autouse=True)
def _fast_password_hashing(settings):
    """Real hashing is slow on purpose; tests only need it to work, not to be strong."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
