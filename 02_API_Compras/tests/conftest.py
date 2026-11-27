import pytest
from tests.support import generate_key_pair


@pytest.fixture(scope="session")
def key_pair() -> tuple[str, str]:
    return generate_key_pair()
