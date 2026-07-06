from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "IT运维智能体VI.O"
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_base_url: str = Field(default="https://api.deepseek.com", alias="LLM_BASE_URL")
    llm_model: str = Field(default="deepseek-v4-flash", alias="LLM_MODEL")
    admin_token: str = Field(default="", alias="ADMIN_TOKEN")
    knowledge_read_token: str = Field(default="", alias="KNOWLEDGE_READ_TOKEN")
    knowledge_sync_token: str = Field(default="", alias="KNOWLEDGE_SYNC_TOKEN")
    ops_read_token: str = Field(default="", alias="OPS_READ_TOKEN")
    audit_read_token: str = Field(default="", alias="AUDIT_READ_TOKEN")
    ticket_create_token: str = Field(default="", alias="TICKET_CREATE_TOKEN")
    bookstack_url: str = Field(default="", alias="BOOKSTACK_URL")
    bookstack_token_id: str = Field(default="", alias="BOOKSTACK_TOKEN_ID")
    bookstack_token_secret: str = Field(default="", alias="BOOKSTACK_TOKEN_SECRET")
    netdata_base_url: str = Field(default="", alias="NETDATA_BASE_URL")
    netdata_timeout_seconds: float = Field(default=2.0, alias="NETDATA_TIMEOUT_SECONDS")
    feishu_app_id: str = Field(default="", alias="FEISHU_APP_ID")
    feishu_app_secret: str = Field(default="", alias="FEISHU_APP_SECRET")
    feishu_card_verification_token: str = Field(default="", alias="FEISHU_CARD_VERIFICATION_TOKEN")
    feishu_card_encrypt_key: str = Field(default="", alias="FEISHU_CARD_ENCRYPT_KEY")
    vector_search_enabled: bool = Field(default=False, alias="VECTOR_SEARCH_ENABLED")
    vector_index_root: str = Field(default="data/vector_index_bge", alias="VECTOR_INDEX_ROOT")
    vector_observation_limit: int = Field(default=4, alias="VECTOR_OBSERVATION_LIMIT")
    ask_rate_limit_per_minute: int = Field(default=60, alias="ASK_RATE_LIMIT_PER_MINUTE")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
