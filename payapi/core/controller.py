import abc

import pydantic

from payapi.core import logs


class Controller[RequestT: pydantic.BaseModel, ResponseT: pydantic.BaseModel](logs.LoggerMixin, abc.ABC):

    @abc.abstractmethod
    def response(self, request: RequestT) -> ResponseT:
        pass
