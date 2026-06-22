from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_dispatcher
from app.services.dispatcher import DispatchAdvisor
from app.schemas.dispatch import DispatchExecute, DispatchDiversion
from app.schemas.common import ResponseModel

router = APIRouter()


@router.get("/pending", response_model=ResponseModel)
def get_pending_advices(
    dispatcher: DispatchAdvisor = Depends(get_dispatcher),
):
    advices = dispatcher.get_pending_advices()
    return ResponseModel(data=advices)


@router.post("/{advice_id}/execute", response_model=ResponseModel)
def execute_dispatch(
    advice_id: int,
    execute_data: DispatchExecute,
    dispatcher: DispatchAdvisor = Depends(get_dispatcher),
):
    advice = dispatcher.execute_dispatch(advice_id, execute_data.executor)
    if not advice:
        raise HTTPException(status_code=404, detail=f"Dispatch advice {advice_id} not found")

    return ResponseModel(
        message=f"Dispatch accepted by {execute_data.executor}",
        data={"response_minutes": advice.response_minutes}
    )


@router.post("/{advice_id}/complete", response_model=ResponseModel)
def complete_dispatch(
    advice_id: int,
    diversion_data: DispatchDiversion,
    dispatcher: DispatchAdvisor = Depends(get_dispatcher),
):
    advice = dispatcher.update_diversion_count(advice_id, diversion_data.diversion_count)
    if not advice:
        raise HTTPException(status_code=404, detail=f"Dispatch advice {advice_id} not found")

    return ResponseModel(
        message=f"Dispatch completed, diverted {diversion_data.diversion_count} people"
    )


@router.post("/{advice_id}/reject", response_model=ResponseModel)
def reject_dispatch(
    advice_id: int,
    dispatcher: DispatchAdvisor = Depends(get_dispatcher),
):
    advice = dispatcher.reject_dispatch(advice_id)
    if not advice:
        raise HTTPException(status_code=404, detail=f"Dispatch advice {advice_id} not found")

    return ResponseModel(message="Dispatch rejected")
