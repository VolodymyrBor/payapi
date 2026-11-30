import uuid
from typing import Never

import injection
import sqlalchemy

from payapi.core.database.db_table import Table
from payapi.core.dependency import Scope
from payapi.modules.shop import db_models as shop_db_models
from payapi.modules.shop.enums import CartStatus

from . import db_models, models


@injection.scoped(Scope.REQUEST)
class PaymentTable(Table[db_models.PaymentDb, models.PaymentGet, models.PaymentCreate, models.PaymentUpdate]):
    db_model_cls = db_models.PaymentDb
    get_model_cls = models.PaymentGet


@injection.scoped(Scope.REQUEST)
class PaymentItemTable(Table[db_models.PaymentItemDb, models.PaymentItemGet, models.PaymentItemCreate, Never]):
    """Items of a payment, never updated: they are a snapshot of the cart"""

    db_model_cls = db_models.PaymentItemDb
    get_model_cls = models.PaymentItemGet

    def copy_cart_items(self, payment_id: uuid.UUID, cart_id: uuid.UUID) -> list[models.PaymentItemGet]:
        """Copy the items of the cart to the payment, in one statement, so they are one consistent state of the cart.

        Nothing is copied if the cart is not active anymore.
        """
        cart_item_db = shop_db_models.CartItemDb
        cart_items = (
            sqlalchemy.select(
                sqlalchemy.literal(payment_id, sqlalchemy.Uuid),
                cart_item_db.product_id,
                cart_item_db.quantity,
                cart_item_db.unit_price,
            )
            .join(shop_db_models.CartDb)
            .where(cart_item_db.cart_id == cart_id, shop_db_models.CartDb.status == CartStatus.ACTIVE)
        )
        statement = (
            sqlalchemy.insert(self.db_model_cls)
            .from_select(['payment_id', 'product_id', 'quantity', 'unit_price'], cart_items)
            .returning(self.db_model_cls)
        )
        with self._writing():
            rows = self.session.scalars(statement).all()
        self.logger.debug('Create %s for payment id %s: %d created', self._model_name, payment_id, len(rows))
        return [self._to_get_model(row) for row in rows]
