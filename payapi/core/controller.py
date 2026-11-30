import abc
import http

import pydantic

from payapi.core import logs


class ControllerError(Exception):
    def __init__(self, status: http.HTTPStatus, message: str):
        super().__init__(message)
        self.status = status


class Controller[RequestT: pydantic.BaseModel, ResponseT: pydantic.BaseModel](logs.LoggerMixin, abc.ABC):

    @abc.abstractmethod
    def response(self, request: RequestT) -> ResponseT:
       pass
