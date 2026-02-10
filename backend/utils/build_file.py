import json

from admin.services.prompt_bundle_service import PromptBundleService
from admin.services.prompt_manager import PromptManager


def build_prompt_with_schema(manager: PromptManager, prompt_key: str) -> str:
    """
    Combines prompt text and JSON schema into a single system prompt.
    """
    bundle_json = manager.get_bundle_for_module(prompt_key)

    if not bundle_json:
        raise ValueError(f"Bundle '{prompt_key}' not found")

    prompt_content = PromptBundleService.get_prompt_for_json(bundle_json)

    schemas = bundle_json.get('schemas')
    schema_json = json.dumps(schemas[0].content, ensure_ascii=False, indent=2)

    system_prompt = "\n\n".join(
        [
            prompt_content,
            "JSON Schema ответа:",
            schema_json
        ]
    )

    return system_prompt
