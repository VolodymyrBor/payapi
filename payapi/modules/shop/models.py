import enum
import uuid

import sqlalchemy
from sqlalchemy import orm

from payapi.core.database.db_models import Base, CreatedAt, Currency, OnDelete, Price, TextEnum, UpdatedAt, UuidPk


class CartStatus(enum.StrEnum):
    ACTIVE = 'active'  # The user can still add or remove products
    CHECKED_OUT = 'checked_out'  # The user paid for the cart
    ABANDONED = 'abandoned'  # The user did not pay and started a new cart


class UserDb(Base):
    __tablename__ = 'users'

    id: orm.Mapped[UuidPk]
    email: orm.Mapped[str] = orm.mapped_column(unique=True)
    name: orm.Mapped[str]
    created_at: orm.Mapped[CreatedAt]
    updated_at: orm.Mapped[UpdatedAt]


class ProductDb(Base):
    __tablename__ = 'products'

    id: orm.Mapped[UuidPk]
    name: orm.Mapped[str]
    price: orm.Mapped[Price]
    currency: orm.Mapped[Currency]
    stock_quantity: orm.Mapped[int]
    created_at: orm.Mapped[CreatedAt]
    updated_at: orm.Mapped[UpdatedAt]


class CartDb(Base):
    __tablename__ = 'carts'

    id: orm.Mapped[UuidPk]
    user_id: orm.Mapped[uuid.UUID] = orm.mapped_column(sqlalchemy.ForeignKey('users.id'))
    status: orm.Mapped[CartStatus] = orm.mapped_column(TextEnum(CartStatus), default=CartStatus.ACTIVE)
    created_at: orm.Mapped[CreatedAt]
    updated_at: orm.Mapped[UpdatedAt]

    items: orm.Mapped[list[CartItemDb]] = orm.relationship()


sqlalchemy.Index('idx_carts_user_id', CartDb.user_id)
# One active cart per user
sqlalchemy.Index(
    'uq_carts_user_id_active',
    CartDb.user_id,
    unique=True,
    postgresql_where=CartDb.status == CartStatus.ACTIVE,
)


class CartItemDb(Base):
    __tablename__ = 'cart_items'

    id: orm.Mapped[UuidPk]
    cart_id: orm.Mapped[uuid.UUID] = orm.mapped_column(
        sqlalchemy.ForeignKey('carts.id', ondelete=OnDelete.CASCADE),
    )
    product_id: orm.Mapped[uuid.UUID] = orm.mapped_column(sqlalchemy.ForeignKey('products.id'))
    quantity: orm.Mapped[int]
    unit_price: orm.Mapped[Price]
    created_at: orm.Mapped[CreatedAt]


sqlalchemy.Index('idx_cart_items_cart_id', CartItemDb.cart_id)


class UserPaymentMethodDb(Base):
    __tablename__ = 'user_payment_methods'

    id: orm.Mapped[UuidPk]
    user_id: orm.Mapped[uuid.UUID] = orm.mapped_column(sqlalchemy.ForeignKey('users.id'))
    provider_token: orm.Mapped[str]
    last_four: orm.Mapped[str | None] = orm.mapped_column(sqlalchemy.CHAR(4))
    is_default: orm.Mapped[bool] = orm.mapped_column(default=False)
    created_at: orm.Mapped[CreatedAt]


sqlalchemy.Index('idx_user_payment_methods_user_id', UserPaymentMethodDb.user_id)
