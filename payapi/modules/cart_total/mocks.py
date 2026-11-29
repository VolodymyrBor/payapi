import decimal
import uuid
from typing import override

import injection

from payapi.core.dependency import Scope
from payapi.core.profiles import Profile
from payapi.modules.shop.db_models import CartItemDb
from payapi.modules.shop.tables import CartItemTable, ProductTable

from . import models
from .services import BaseCartTotalService, CartTotalError


@injection.mod(Profile.MOCKED).scoped(Scope.REQUEST, on=BaseCartTotalService)
class MockCartTotalService(BaseCartTotalService):
    """Calculates the total in the app, like the real service: the sum of `quantity * unit_price` of the items.

    The currency is the one of the first item's product: the mock assumes every item has the same currency.
    """

    def __init__(self, cart_item_table: CartItemTable, product_table: ProductTable):
        self.cart_item_table = cart_item_table
        self.product_table = product_table

    @override
    def _get_total(self, cart_id: uuid.UUID) -> models.CartTotal:
        items = self.cart_item_table.find_many(CartItemDb.cart_id == cart_id)
        if not items:
            raise CartTotalError(cart_id, 'the cart has no items')
        return models.CartTotal(
            amount=sum((item.quantity * item.unit_price for item in items), decimal.Decimal(0)),
            currency=self.product_table.get(items[0].product_id).currency,
        )
