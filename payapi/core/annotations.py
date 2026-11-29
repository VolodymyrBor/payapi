from typing import Annotated

import pydantic

# Numbers
type Port = Annotated[int, pydantic.Field(ge=1, le=65535)]

# Strings
type NotEmptyStr = Annotated[str, pydantic.Field(min_length=1)]
