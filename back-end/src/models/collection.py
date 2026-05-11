from pydantic import BaseModel, Field


class CollectionCreateRequest(BaseModel):
    # Nome só com letras/dígitos/_/- ; previne path traversal e injeção em queries.
    name: str = Field(
        ...,
        min_length=1,
        max_length=64,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )
    vector_size: int = Field(default=1536, ge=64, le=4096)


class CollectionListResponse(BaseModel):
    collections: list[str]


class UploadResponse(BaseModel):
    collection: str
    chunks: int
