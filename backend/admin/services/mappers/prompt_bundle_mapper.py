from admin.schemas import PromptBundleResponse, BundleSchemaInfo
from models import PromptBundle


class PromptBundleMapper:

    @staticmethod
    def to_response(bundle: PromptBundle) -> PromptBundleResponse:
        return PromptBundleResponse(
            id=bundle.id,
            name=bundle.name,
            description=bundle.description,
            module_name=bundle.module_name,
            weight=bundle.weight,
            prompt_id=bundle.prompt_id,
            prompt_name=bundle.prompt.name,
            prompt_title=bundle.prompt.title,
            schemas=[
                BundleSchemaInfo(
                    id=ps.schema.id,
                    name=ps.schema.name,
                    title=ps.schema.title,
                    order=ps.order,
                    is_required=ps.is_required,
                )
                for ps in bundle.prompt_schemas
            ],
            created_at=bundle.created_at,
            updated_at=bundle.updated_at,
        )
