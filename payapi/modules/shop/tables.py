import injection

from payapi.core.database.db_table import Table
from payapi.core.dependency import Scope

from . import db_models, models


@injection.scoped(Scope.REQUEST)
class UserTable(Table[db_models.UserDb, models.UserGet, models.UserCreate, models.UserUpdate]):
    db_model_cls = db_models.UserDb
    get_model_cls = models.UserGet


@injection.scoped(Scope.REQUEST)
class ProductTable(Table[db_models.ProductDb, models.ProductGet, models.ProductCreate, models.ProductUpdate]):
    db_model_cls = db_models.ProductDb
    get_model_cls = models.ProductGet


@injection.scoped(Scope.REQUEST)
class CartTable(Table[db_models.CartDb, models.CartGet, models.CartCreate, models.CartUpdate]):
    db_model_cls = db_models.CartDb
    get_model_cls = models.CartGet


@injection.scoped(Scope.REQUEST)
class CartItemTable(Table[db_models.CartItemDb, models.CartItemGet, models.CartItemCreate, models.CartItemUpdate]):
    db_model_cls = db_models.CartItemDb
    get_model_cls = models.CartItemGet


@injection.scoped(Scope.REQUEST)
class UserPaymentMethodTable(
    Table[
        db_models.UserPaymentMethodDb,
        models.UserPaymentMethodGet,
        models.UserPaymentMethodCreate,
        models.UserPaymentMethodUpdate,
    ],
):
    db_model_cls = db_models.UserPaymentMethodDb
    get_model_cls = models.UserPaymentMethodGet
