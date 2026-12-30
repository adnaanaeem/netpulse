"""Tests must never touch the real Windows Credential Manager: a test once deleted the owner's saved router login."""
import keyring
import pytest

_fake: dict = {}


def _get(service, name):
    return _fake.get((service, name))


def _set(service, name, value):
    _fake[(service, name)] = value


def _delete(service, name):
    _fake.pop((service, name), None)


# replaced for the whole test session (netpulse looks keyring functions up at call time)
keyring.get_password, keyring.set_password, keyring.delete_password = _get, _set, _delete


@pytest.fixture(autouse=True)
def _clean_fake_store():
    _fake.clear()
    yield


def test_keyring_is_isolated():
    keyring.set_password("NetPulse", "router", "x")
    assert _fake and keyring.get_password("NetPulse", "router") == "x"
