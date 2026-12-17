from src.infra.db.convertors.base import model_converter
from src.infra.db.dto.projection import (
    InputProgressDTO,
    ProjectionOffsetDTO,
)
from src.infra.db.models.projection import (
    InputProgressModel,
    ProjectionOffsetModel,
)


class ProjectionOffsetModelConvertor:
    to_orm = model_converter(ProjectionOffsetDTO, ProjectionOffsetModel)
    from_orm = model_converter(ProjectionOffsetModel, ProjectionOffsetDTO)


class InputProgressModelConvertor:
    to_orm = model_converter(InputProgressDTO, InputProgressModel)
    from_orm = model_converter(InputProgressModel, InputProgressDTO)
