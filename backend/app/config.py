from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    database_url: str = "postgresql+psycopg://zigzag:zigzag@localhost:5432/zigzag"
    redis_url: str = "redis://localhost:6379/0"
    # Browser origins allowed to call the API (JSON list in the environment);
    # the default is the Expo web dev server.
    cors_origins: list[str] = ["http://localhost:8081"]

    # Empty: the agents call the data sources directly instead of through MCP.
    mcp_weather_url: str = ""
    mcp_transport_url: str = ""
    mcp_places_url: str = ""
    # Key expected in the X-API-Key header; empty disables the check.
    api_key: str = ""
    llm_api_key: str = ""
    places_api_key: str = ""
    datatourisme_api_key: str = ""
    datatourisme_base_url: str = "https://api.datatourisme.fr/v1"
    osm_overpass_url: str = "https://overpass-api.de/api/interpreter"
    idfm_api_key: str = ""
    idfm_prim_base_url: str = "https://prim.iledefrance-mobilites.fr/marketplace"
    idfm_gtfs_url: str = (
        "https://data.iledefrance-mobilites.fr/api/explore/v2.1/catalog/datasets/"
        "offre-horaires-tc-gtfs-idfm/files/a925e164271e4bca93433756d6a340d1"
    )
    acceslibre_api_key: str = ""
    acceslibre_base_url: str = "https://acceslibre.beta.gouv.fr/api"
    weather_api_key: str = ""

    cache_ttl_poi_query_seconds: int = 3600
    cache_ttl_poi_detail_seconds: int = 21600
    cache_ttl_journey_seconds: int = 900
    cache_ttl_disruptions_seconds: int = 180
    cache_stale_ttl_seconds: int = 86400

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
