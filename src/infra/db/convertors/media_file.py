from src.infra.db.convertors.base import model_converter
from src.infra.db.dto.media_file import MediaFileDTO
from src.infra.db.models.media_file import MediaFileModel


class MediaFileModelConvertor:
    to_orm = model_converter(MediaFileDTO, MediaFileModel)
    from_orm = model_converter(MediaFileModel, MediaFileDTO)
