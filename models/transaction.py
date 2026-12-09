from pydantic import BaseModel, Field


class AmountIn(BaseModel):
    amount: float = Field(..., gt=0, description="Montant de l'opération (strictement positif)")