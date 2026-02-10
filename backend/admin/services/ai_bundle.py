from dataclasses import dataclass
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from admin.crud import prompt_bundle_crud
from core.config import Config
import json


@dataclass
class AIBundle:
    name: str
    model: str
    temperature: float
    system_prompt: str
    schemas: List[Dict[str, Any]]

    def build_messages(self, user_content: str) -> List[Dict[str, str]]:
        """Build messages matching the old format exactly"""
        system_content = self.system_prompt

        if self.schemas:
            first_schema = self.schemas[0]
            schema_json = json.dumps(
                first_schema["content"],
                ensure_ascii=False,
                indent=2
            )

            system_content = "\n\n".join([
                system_content,
                "JSON Schema ответа:",
                schema_json
            ])

        return [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ]


class AIBundleFactory:
    @staticmethod
    def from_module(db: Session, module_name: str) -> AIBundle:
        bundle_orm = prompt_bundle_crud.get_by_module(
            db, module_name=module_name
        )
        if not bundle_orm:
            raise ValueError(f"Bundle '{module_name}' not found")

        schemas = [
            {"content": s.schema.content, "name": s.schema.name}
            for s in sorted(bundle_orm.prompt_schemas, key=lambda x: x.order)
        ]

        return AIBundle(
            name=bundle_orm.name,
            model=getattr(bundle_orm.prompt, "model", Config.AI_MODEL),
            temperature=getattr(bundle_orm.prompt, "temperature", 0.0),
            system_prompt=bundle_orm.prompt.content,
            schemas=schemas
        )
