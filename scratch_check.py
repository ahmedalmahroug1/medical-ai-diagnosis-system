import asyncio
from app.evaluation.compare import run_config, EvalConfig, PATIENT_MODEL
from app.evaluation.vignettes import SAMPLE_VIGNETTES
from app.llm.openai_gateway import OpenAIGateway
from app.llm.base import ModelTier
import logging

async def main():
    logging.basicConfig(level=logging.WARNING)
    config = EvalConfig(name="gpt-4o / PubMed", reasoning_model="gpt-4o", use_pubmed=True)
    patient_gateway = OpenAIGateway(models={
        ModelTier.FAST: PATIENT_MODEL,
        ModelTier.REASONING: PATIENT_MODEL,
    })
    report = await run_config(config, SAMPLE_VIGNETTES, patient_gateway=patient_gateway)
    for p in report.predictions:
        print(f"Vignette: {p.vignette_id}")
        print(f"  Converged: {p.converged}")
        print(f"  Expected: {p.expected_condition}")
        print(f"  Predicted: {p.predicted_condition}")
        print(f"  Confidence: {p.confidence}")
        print(f"  Correct: {p.correct}")

if __name__ == "__main__":
    asyncio.run(main())
