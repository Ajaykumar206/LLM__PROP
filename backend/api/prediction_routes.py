from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.services.ml_prediction_service import ml_prediction_service
from backend.services.explanation_service import explanation_service
from backend.schemas.prediction_schema import ExplanationRequest, ExplanationResponse

router = APIRouter(tags=["ML Predictions & Generalization"])


class MLDirectPredictionRequest(BaseModel):
    formula: str
    crystal_system: Optional[str] = None
    space_group_number: Optional[int] = None
    volume_A3: Optional[float] = None
    number_of_sites: Optional[int] = None
    lattice_a_A: Optional[float] = None
    lattice_b_A: Optional[float] = None
    lattice_c_A: Optional[float] = None
    alpha_degree: Optional[float] = None
    beta_degree: Optional[float] = None
    gamma_degree: Optional[float] = None


@router.post("/predictions")
def predict_properties(req: MLDirectPredictionRequest):
    res = ml_prediction_service.predict(
        formula=req.formula,
        crystal_system=req.crystal_system,
        space_group_number=req.space_group_number,
        volume_A3=req.volume_A3,
        number_of_sites=req.number_of_sites,
        lattice_a_A=req.lattice_a_A,
        lattice_b_A=req.lattice_b_A,
        lattice_c_A=req.lattice_c_A,
        alpha_degree=req.alpha_degree,
        beta_degree=req.beta_degree,
        gamma_degree=req.gamma_degree,
    )
    if res.get("status") == "error":
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@router.get("/predictions/metrics")
def get_ml_generalization_report():
    return ml_prediction_service.get_evaluation_report()


@router.post("/explanations", response_model=ExplanationResponse)
def generate_explanation(req: ExplanationRequest) -> ExplanationResponse:
    return explanation_service.generate_explanation(req)
