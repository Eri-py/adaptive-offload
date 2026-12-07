"""Response body of the health endpoint."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Liveness plus whether the detection model finished loading."""

    status: str
    model_loaded: bool
