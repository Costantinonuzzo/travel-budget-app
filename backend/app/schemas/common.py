from decimal import Decimal
from typing import Annotated

from pydantic import Field, PlainSerializer

# Importi monetari: NUMERIC(12, 2) nel DB, stringa con due decimali nel JSON ("850.00").
# Mai float: in ingresso si accettano stringhe o numeri, in uscita sempre stringhe.
Money = Annotated[
    Decimal,
    Field(ge=0, max_digits=12, decimal_places=2, examples=["850.00"]),
    PlainSerializer(lambda value: f"{value:.2f}", return_type=str, when_used="json"),
]

# Importo che può essere negativo (es. residuo di budget sforato): stesso formato in uscita
SignedMoney = Annotated[
    Decimal,
    Field(max_digits=12, decimal_places=2, examples=["-35.50"]),
    PlainSerializer(lambda value: f"{value:.2f}", return_type=str, when_used="json"),
]
