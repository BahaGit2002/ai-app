from admin.crud import CRUDBase
from admin.models import Layout
from schemas import LayoutUpdate, LayoutCreate


class CRUDLayout(CRUDBase[Layout, LayoutCreate, LayoutUpdate]):
    pass


layout = CRUDLayout(Layout)
