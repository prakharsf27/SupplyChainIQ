import pytest

from app.core.config import Settings


def test_cors_origin_list_parses_comma_separated_origins() -> None:
    settings = Settings(cors_origins="http://localhost:5173, https://app.example.com ,")
    assert settings.cors_origin_list == ["http://localhost:5173", "https://app.example.com"]


def test_invalid_environment_raises_value_error() -> None:
    with pytest.raises(ValueError, match="ENVIRONMENT must be one of"):
        Settings(environment="invalid_env")


def test_bedrock_configured_flag() -> None:
    assert Settings(bedrock_model_id="").is_bedrock_configured is False
    bedrock_settings = Settings(bedrock_model_id="anthropic.claude-3-5-sonnet-20241022-v2:0")
    assert bedrock_settings.is_bedrock_configured is True
