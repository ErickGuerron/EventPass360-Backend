"""Hash Argon2id de contraseñas: nunca almacena el texto plano y verifica sin lanzar errores."""

from src.infrastructure.security.password_hasher import Argon2PasswordHasher


def test_hash_is_argon2id_and_never_contains_plain_password():
    hasher = Argon2PasswordHasher()

    password_hash = hasher.hash("ClaveSegura123")

    assert password_hash.startswith("$argon2id$")
    assert "ClaveSegura123" not in password_hash


def test_verify_accepts_only_the_original_password():
    hasher = Argon2PasswordHasher()
    password_hash = hasher.hash("ClaveSegura123")

    assert hasher.verify(password_hash, "ClaveSegura123") is True
    assert hasher.verify(password_hash, "ClaveSegura124") is False


def test_verify_returns_false_for_malformed_stored_hash():
    assert Argon2PasswordHasher().verify("no-es-un-hash", "ClaveSegura123") is False


def test_same_password_produces_different_salted_hashes():
    hasher = Argon2PasswordHasher()

    assert hasher.hash("ClaveSegura123") != hasher.hash("ClaveSegura123")


def test_dummy_verification_never_raises():
    Argon2PasswordHasher().verify_against_dummy("cualquier-cosa")
