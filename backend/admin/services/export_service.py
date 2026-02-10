import json
from pathlib import Path
from typing import Dict, Any
from sqlalchemy.orm import Session
from datetime import datetime

from admin.crud import prompt_crud, json_schema_crud
from admin.models.prompt import Prompt
from admin.models.json_schema import JsonSchema


class ExportService:
    def __init__(self, db: Session):
        self.db = db

    def export_prompts_to_files(self, export_dir: Path) -> Dict[str, Any]:
        """
        Экспортировать все текущие версии промптов в файлы

        Args:
            export_dir: Директория для экспорта

        Returns:
            Статистика экспорта
        """
        if not export_dir.exists():
            export_dir.mkdir(parents=True)

        prompts_dir = export_dir / "prompts_export"
        schemas_dir = export_dir / "schemas_export"
        prompts_dir.mkdir(exist_ok=True)
        schemas_dir.mkdir(exist_ok=True)

        stats = {
            "prompts_exported": 0,
            "schemas_exported": 0,
            "export_dir": str(export_dir),
            "timestamp": datetime.utcnow().isoformat()
        }

        prompts = self.db.query(Prompt).filter(Prompt.is_current == True).all()
        for prompt in prompts:
            file_path = prompts_dir / f"{prompt.name.upper()}.txt"
            file_path.write_text(prompt.content, encoding="utf-8")
            stats["prompts_exported"] += 1

        schemas = self.db.query(JsonSchema).filter(JsonSchema.is_current == True).all()
        for schema in schemas:
            file_path = schemas_dir / f"{schema.name.upper()}.json"
            file_path.write_text(
                json.dumps(schema.content, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            stats["schemas_exported"] += 1

        meta_file = export_dir / "export_meta.json"
        meta_file.write_text(json.dumps(stats, indent=2, ensure_ascii=False))

        return stats

    def export_single_prompt(self, prompt_id: int, export_dir: Path) -> bool:
        """Экспортировать один промпт"""
        prompt = prompt_crud.get(self.db, id=prompt_id)
        if not prompt:
            return False

        prompts_dir = export_dir / "prompts_export"
        prompts_dir.mkdir(parents=True, exist_ok=True)

        file_path = prompts_dir / f"{prompt.name.upper()}_V{prompt.version.replace('.', '_')}.txt"
        file_path.write_text(prompt.content, encoding="utf-8")

        return True

    def export_single_schema(self, schema_id: int, export_dir: Path) -> bool:
        """Экспортировать одну схему"""
        schema = json_schema_crud.get(self.db, id=schema_id)
        if not schema:
            return False

        schemas_dir = export_dir / "schemas_export"
        schemas_dir.mkdir(parents=True, exist_ok=True)

        file_path = schemas_dir / f"{schema.name.upper()}_V{schema.version.replace('.', '_')}.json"
        file_path.write_text(
            json.dumps(schema.content, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        return True