import abc
import http
import uuid
from typing import Self, override

import httpx
import pydantic

from payapi.configs.app_configs import AppConfig
from payapi.configs.cart_total_configs import CartTotalServiceConfig
from payapi.core.dependency import Scope, scoped_conf_connection_manager
from payapi.core.http_client import HttpClient

from . import models


class CartTotalError(Exception):
    def __init__(self, cart_id: uuid.UUID):
        super().__init__(f'The total of the cart {cart_id} could not be calculated')
        self.cart_id = cart_id


class BaseCartTotalService(abc.ABC):
    """Calculates how much to pay for a cart. Inject this interface, not an implementation."""

    @abc.abstractmethod
    def get_total(self, cart_id: uuid.UUID) -> models.CartTotal:
        """Raises `CartTotalError` when the total can't be calculated"""


@scoped_conf_connection_manager(Scope.LIFESPAN, on=[BaseCartTotalService])
class CartTotalService(HttpClient[CartTotalServiceConfig], BaseCartTotalService):
    """Client of the existing service that calculates the totals"""

    @override
    @classmethod
    def from_config(cls, config: AppConfig) -> Self:
        return cls(config.cart_total_service)

    @override
    def get_total(self, cart_id: uuid.UUID) -> models.CartTotal:
        try:
            response = self.request(
                http.HTTPMethod.POST,
                self.config.cart_total,
                json=models.CartTotalRequest(cart_id=cart_id).model_dump(mode='json'),
            )
            return models.CartTotal.model_validate_json(response.content)
        except (httpx.HTTPError, pydantic.ValidationError) as error:
            raise CartTotalError(cart_id) from error
