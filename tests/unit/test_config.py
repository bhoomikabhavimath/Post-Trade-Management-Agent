
from app.core.config import Settings


def test_settings_defaults():
    settings = Settings(_env_file=None)

    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.app_version == "0.1.0"


def test_settings_override():
    settings = Settings(
        environment="testing",
        log_level="DEBUG",
        _env_file=None,
    )

    assert settings.environment == "testing"
    assert settings.log_level == "DEBUG"
