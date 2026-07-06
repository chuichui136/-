import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth.security import require_permission
from app.user_templates.repository import (
    InMemoryUserTemplateRepository,
    UserTemplateNotFoundError,
    UserTemplateRepository,
)
from app.user_templates.schemas import (
    TemplateValue,
    UserTemplate,
    UserTemplateCreate,
    UserTemplateRenderRequest,
    UserTemplateRenderResponse,
    UserTemplateUpdate,
)

router = APIRouter(prefix="/user-templates", tags=["user-templates"])

_repository = InMemoryUserTemplateRepository()
_placeholder_pattern = re.compile(r"{{\s*([A-Za-z_][A-Za-z0-9_]*)\s*}}")


def get_user_template_repository() -> UserTemplateRepository:
    return _repository


RepositoryDependency = Annotated[
    UserTemplateRepository,
    Depends(get_user_template_repository),
]


@router.post(
    "",
    response_model=UserTemplate,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user template",
    dependencies=[Depends(require_permission("user_templates:create"))],
)
def create_user_template(
    payload: UserTemplateCreate,
    repository: RepositoryDependency,
) -> UserTemplate:
    return repository.create(payload)


@router.get(
    "",
    response_model=list[UserTemplate],
    summary="List user templates",
    dependencies=[Depends(require_permission("user_templates:read"))],
)
def list_user_templates(
    repository: RepositoryDependency,
    include_inactive: bool = True,
) -> list[UserTemplate]:
    return repository.list(include_inactive=include_inactive)


@router.get(
    "/{template_id}",
    response_model=UserTemplate,
    summary="Get a user template",
    dependencies=[Depends(require_permission("user_templates:read"))],
)
def get_user_template(
    template_id: UUID,
    repository: RepositoryDependency,
) -> UserTemplate:
    try:
        return repository.get(template_id)
    except UserTemplateNotFoundError as exc:
        raise _not_found_error(exc.template_id) from exc


@router.patch(
    "/{template_id}",
    response_model=UserTemplate,
    summary="Update a user template",
    dependencies=[Depends(require_permission("user_templates:update"))],
)
def update_user_template(
    template_id: UUID,
    payload: UserTemplateUpdate,
    repository: RepositoryDependency,
) -> UserTemplate:
    try:
        return repository.update(template_id, payload)
    except UserTemplateNotFoundError as exc:
        raise _not_found_error(exc.template_id) from exc


@router.delete(
    "/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user template",
    dependencies=[Depends(require_permission("user_templates:delete"))],
)
def delete_user_template(
    template_id: UUID,
    repository: RepositoryDependency,
) -> Response:
    try:
        repository.delete(template_id)
    except UserTemplateNotFoundError as exc:
        raise _not_found_error(exc.template_id) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{template_id}/render",
    response_model=UserTemplateRenderResponse,
    summary="Render a user template",
    dependencies=[Depends(require_permission("user_templates:render"))],
)
def render_user_template(
    template_id: UUID,
    payload: UserTemplateRenderRequest,
    repository: RepositoryDependency,
) -> UserTemplateRenderResponse:
    try:
        template = repository.get(template_id)
    except UserTemplateNotFoundError as exc:
        raise _not_found_error(exc.template_id) from exc

    variables = _resolve_render_variables(template, payload.variables)
    missing_placeholders = sorted(
        {name for name in _placeholder_pattern.findall(template.content)}
        - set(variables)
    )
    if missing_placeholders:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "template content references unknown variables",
                "variables": missing_placeholders,
            },
        )

    return UserTemplateRenderResponse(
        template_id=template.id,
        rendered_content=_render_content(template.content, variables),
        variables=variables,
    )


def _not_found_error(template_id: UUID) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={
            "message": "user template not found",
            "template_id": str(template_id),
        },
    )


def _resolve_render_variables(
    template: UserTemplate,
    input_variables: dict[str, TemplateValue],
) -> dict[str, TemplateValue]:
    resolved_variables: dict[str, TemplateValue] = {}
    missing_required: list[str] = []

    for variable in template.variables:
        if variable.name in input_variables:
            resolved_variables[variable.name] = input_variables[variable.name]
        elif variable.default is not None:
            resolved_variables[variable.name] = variable.default
        elif variable.required:
            missing_required.append(variable.name)
        else:
            resolved_variables[variable.name] = None

    if missing_required:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": "required template variables are missing",
                "variables": missing_required,
            },
        )

    return resolved_variables


def _render_content(content: str, variables: dict[str, TemplateValue]) -> str:
    def replace(match: re.Match[str]) -> str:
        value = variables[match.group(1)]
        if value is None:
            return ""
        return str(value)

    return _placeholder_pattern.sub(replace, content)
