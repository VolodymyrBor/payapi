import decimal
from typing import Annotated

import pydantic

# Numbers
type Port = Annotated[int, pydantic.Field(ge=1, le=65535)]
type Price = Annotated[decimal.Decimal, pydantic.Field(max_digits=12, decimal_places=2)]  # NUMERIC(12, 2)

# Strings
type NotEmptyStr = Annotated[str, pydantic.Field(min_length=1)]
type CurrencyCode = Annotated[str, pydantic.Field(min_length=3, max_length=3)]  # CHAR(3), e.g. `USD`
type CardLastFour = Annotated[str, pydantic.Field(pattern=r'^\d{4}$')]  # CHAR(4)
