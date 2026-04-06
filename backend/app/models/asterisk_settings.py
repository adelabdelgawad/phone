import re

from pydantic import BaseModel, Field, field_validator

HOSTNAME_PATTERN = re.compile(
    r"^(?!-)([a-zA-Z0-9-]{1,63}(?<!-)\.)*[a-zA-Z0-9-]{1,63}(?<!-)$"
)
IP_PATTERN = re.compile(
    r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$"
)


class AsteriskSettings(BaseModel):
    host: str = Field(..., min_length=1, max_length=255)
    port: int = Field(default=5060, ge=1, le=65535)
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)

    @field_validator("host")
    @classmethod
    def validate_host(cls, v: str) -> str:
        v = v.strip()
        if IP_PATTERN.match(v):
            return v
        if HOSTNAME_PATTERN.match(v):
            return v
        raise ValueError("Invalid hostname or IP address")

    def masked(self) -> dict:
        return {**self.model_dump(), "password": "***"}

    def __repr__(self) -> str:
        return (
            f"AsteriskSettings(host={self.host!r}, port={self.port}, "
            f"username={self.username!r}, password='***')"
        )

    def __str__(self) -> str:
        return self.__repr__()
