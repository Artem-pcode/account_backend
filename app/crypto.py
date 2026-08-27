from cryptography.fernet import Fernet, InvalidToken

from .config import settings

_fernet = Fernet(settings.encryption_key.encode())


def encrypt(value: str) -> str:
    return _fernet.encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet.decrypt(token.encode()).decode()
    except InvalidToken as e:
        # Практически всегда означает, что ENCRYPTION_KEY поменялся/не совпадает с тем,
        # которым эта запись была зашифрована — критическая ошибка конфигурации, не глотаем её.
        raise RuntimeError(
            "Не удалось расшифровать значение — проверьте, что ENCRYPTION_KEY не менялся."
        ) from e
