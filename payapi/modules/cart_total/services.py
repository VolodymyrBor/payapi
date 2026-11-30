import abc
import http
import uuid
from typing import Self, override

import httpx
import pydantic

from payapi.configs.app_configs import AppConfig
from payapi.configs.cart_total_configs import CartTotalServiceConfig
from payapi.core import errors, logs
from payapi.core.dependency import Scope, scoped_conf_connection_manager
from payapi.core.http_client import HttpClient

from . import models


class CartTotalError(errors.ExternalServiceError):
    def __init__(self, cart_id: uuid.UUID, reason: str):
        super().__init__('The total of the cart is unavailable')
        self.cart_id = cart_id
        self.reason = reason  # Internal details, kept out of the message for the client


class BaseCartTotalService(logs.LoggerMixin, abc.ABC):
    """Calculates how much to pay for a cart. Inject this interface, not an implementation.

    Implementations provide `_get_total`. A calculated total is logged at INFO and a failure at WARNING,
    under `payapi.cart_total`.
    """

    logger_name = 'cart_total'

    def get_total(self, cart_id: uuid.UUID) -> models.CartTotal:
        """Raises `CartTotalError` when the total can't be calculated"""
        try:
            total = self._get_total(cart_id)
        except CartTotalError:
            self.logger.warning('Failed to calculate total amount for cart id %s', cart_id)
            raise
        self.logger.info('Calculated total amount %s %s for cart id %s', total.amount, total.currency, cart_id)
        return total

    @abc.abstractmethod
    def _get_total(self, cart_id: uuid.UUID) -> models.CartTotal:
        pass


@scoped_conf_connection_manager(Scope.LIFESPAN, on=[BaseCartTotalService])
class CartTotalService(HttpClient[CartTotalServiceConfig], BaseCartTotalService):
    """Client of the existing service that calculates the totals"""

    @override
    @classmethod
    def from_config(cls, config: AppConfig) -> Self:
        return cls(config.cart_total_service)

    @override
    def _get_total(self, cart_id: uuid.UUID) -> models.CartTotal:
        try:
            response = self.request(
                http.HTTPMethod.POST,
                self.config.cart_total,
                json=models.CartTotalRequest(cart_id=cart_id).model_dump(mode='json'),
            )
            return models.CartTotal.model_validate_json(response.content)
        except httpx.HTTPError as error:
            raise CartTotalError(cart_id, str(error)) from error
        except pydantic.ValidationError as error:
            raise CartTotalError(cart_id, f'invalid answer of the service ({error.error_count()} errors)') from error
