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
    """Ingest knowledge from an uploaded file (TXT, MD, PDF, PNG, JPG).

    Re-uploading with the same `document_id` OVERWRITES existing chunks for that
    document instead of creating duplicates.
    """
    return await training_service.train_from_file(request)
