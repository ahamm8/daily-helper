import base64
import hashlib
import os

from cryptography.fernet import Fernet


def fernet() -> Fernet:
    secret = os.environ["TOKEN_KEY"].encode()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret).digest()))


def encrypt(text: str) -> str:
    return fernet().encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    return fernet().decrypt(token.encode()).decode()
