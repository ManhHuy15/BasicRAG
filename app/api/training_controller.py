from fastapi import APIRouter, Depends

from core.security import verify_service_key
from dependencies import get_training_service
from dto.request import TrainFileRequest
from dto.response import BaseResponse, TrainingData
from interfaces import TrainingServiceInterface

router = APIRouter(
    prefix="/api/training",
    tags=["Training"],
    dependencies=[Depends(verify_service_key)],
)


@router.post("/base-knowledge", response_model=BaseResponse[TrainingData])
async def train_with_file(
    request: TrainFileRequest = Depends(),
    training_service: TrainingServiceInterface = Depends(get_training_service),
):
    """Nạp kiến thức từ file (TXT, MD, PDF, PNG, JPG).

    Gửi lại cùng document_id sẽ GHI ĐÈ kiến thức cũ của tài liệu đó,
    không nhân đôi dữ liệu.
    """
    return await training_service.train_from_file(request)
