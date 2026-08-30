from pydantic import BaseModel


class Holding(BaseModel):
    name: str
    weight_pct: float | None = None


class HoldingsResponse(BaseModel):
    product_id: str
    holdings: list[Holding]
