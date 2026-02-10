from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc

from admin.models.prompt import Prompt
from admin.schemas.prompt import PromptCreate, PromptUpdate, PromptCreateVersion
from .base import CRUDBase


class CRUDPrompt(CRUDBase[Prompt, PromptCreate, PromptUpdate]):
    def get_by_name(self, db: Session, *, name: str) -> Optional[Prompt]:
        return db.query(Prompt).filter(Prompt.name == name.upper()).first()

    def get_by_module(self, db: Session, *, module_name: str) -> List[Prompt]:
        return db.query(Prompt).filter(Prompt.module_name == module_name).all()

    def get_current_version(self, db: Session, *, name: str) -> Optional[Prompt]:
        return db.query(Prompt).filter(
            and_(
                Prompt.name == name.upper(),
                Prompt.is_current == True,
            )
        ).first()

    def get_versions(self, db: Session, *, name: str) -> List[Prompt]:
        return db.query(Prompt).filter(
            Prompt.name == name.upper()
        ).order_by(desc(Prompt.created_at)).all()

    def create_with_version(
            self, db: Session, *, obj_in: PromptCreateVersion, previous_version_id: Optional[int] = None
    ) -> Prompt:
        """ Снимаем флаг is_current у предыдущей версии и создаем новую """
        if obj_in.make_current:
            db.query(Prompt).filter(
                and_(
                    Prompt.name == obj_in.name.upper(),
                    Prompt.is_current == True
                )
            ).update({"is_current": False})

        prompt_data = obj_in.dict(exclude={'make_current', 'new_version'})
        prompt_data.update({
            "version": obj_in.new_version,
            "is_current": obj_in.make_current,
            "previous_version_id": previous_version_id
        })

        db_obj = Prompt(**prompt_data)
        db.add(db_obj)
        db.commit()
        db.refresh(db_obj)
        return db_obj

    def increment_usage(self, db: Session, *, prompt_id: int, tokens_used: int) -> Prompt:
        prompt = self.get(db, id=prompt_id)
        if prompt:
            prompt.usage_count += 1
            prompt.total_tokens_used += tokens_used
            db.add(prompt)
            db.commit()
            db.refresh(prompt)
        return prompt

    def search(
            self, db: Session, *,
            query: Optional[str] = None,
            module_name: Optional[str] = None,
            is_current: Optional[bool] = None,
            skip: int = 0,
            limit: int = 100
    ) -> List[Prompt]:
        filters = []

        if query:
            filters.append(
                or_(
                    Prompt.name.ilike(f"%{query}%"),
                    Prompt.title.ilike(f"%{query}%"),
                    Prompt.description.ilike(f"%{query}%")
                )
            )

        if module_name:
            filters.append(Prompt.module_name == module_name)

        if is_current is not None:
            filters.append(Prompt.is_current == is_current)

        return db.query(Prompt).filter(and_(*filters)).offset(skip).limit(limit).all()


prompt = CRUDPrompt(Prompt)
