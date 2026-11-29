import injection

from payapi.core.database.db_table import Table
from payapi.core.dependency import Scope

from . import db_models, models


@injection.scoped(Scope.REQUEST)
class PaymentTable(Table[db_models.PaymentDb, models.PaymentGet, models.PaymentCreate, models.PaymentUpdate]):
    db_model_cls = db_models.PaymentDb
    get_model_cls = models.PaymentGet
