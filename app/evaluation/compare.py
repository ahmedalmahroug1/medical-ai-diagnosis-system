"""
app/evaluation/compare.py
-------------------------
Sweep the evaluation across configurations and tabulate the results — the tool
for the Results chapter. Each configuration varies the model and/or the RAG setup;
every configuration is run over the SAME vignette set so the comparison is fair.

    python -m app.evaluation.compare

It is LIVE: it builds OpenAI-backed services (needs OPENAI_API_KEY) and, for
RAG-enabled configs, hits PubMed. Cost and time scale with
(configs × vignettes × calls-per-consultation), so start with a few vignettes and
a couple of configs, then scale up once it looks right. Edit `DEFAULT_CONFIGS` and
swap in your clinician-reviewed vignette set before citing any numbers.

What it reports per config: convergence, top-1 accuracy, ECE, Brier, and mean
latency — the columns you compare in the thesis. Latency is wall-clock per
consultation; it is only meaningful on the live gateway (it is ~0 with a fake).
The table renderer is pure, so it is unit-tested independently of any live run.
"""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass

from app.config import settings
from app.evaluation.harness import EvaluationHarness
from app.evaluation.metrics import EvaluationReport, build_report
from app.evaluation.patient import llm_patient_factory
from app.evaluation.vignettes import SAMPLE_VIGNETTES, Vignette
from app.llm.base import LLMGateway, ModelTier
from app.llm.factory import make_gateway
from app.orchestration.service import ConsultationService
from app.paths.diagnosis import DiagnosisPath, Milestone
from app.paths.lab_review import LabReviewPath
from app.paths.treatment import TreatmentPath
from app.persistence.database import Database
from app.persistence.store import ConsultationStore
from app.routing import LLMClassifier, Router
from app.safety.guard import SafetyGuard

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EvalConfig:
    """One point in the comparison grid."""
    name: str
    reasoning_model: str               # model used for diagnosis + milestone reasoning
    fast_model: str | None = None      # model used for the guard/classifier (default: settings)
    use_pubmed: bool = False           # literature RAG on/off (report context only by default)
    pubmed_max_results: int = 5
    use_kb_rerank: bool = False        # closed-36 KB light re-ranking node on/off
    use_kb_fusion: bool = False        # KB reciprocal-rank fusion (retrieval that helps coverage)
    evidence_can_override: bool = False  # allow the evidence step to re-pick the lead (ablation)
    max_interview_iterations: int = 8  # interview turn cap before forcing the milestone
    build_report: bool = True          # draft the clinician report node (off in accuracy eval to save tokens)
    lean: bool = False                 # minimal milestone graph (identical top-k, far fewer tokens)
    ensemble_k: int = 1                # self-consistency: sample the differential K times + RRF-fuse (K>1 needs temp>0)
    ensemble_temperature: float = 0.7  # temperature for the ensemble samples (diversity source)
    ensemble_delay_s: float = 0.0      # pacing between ensemble samples (avoid free-tier 429 bursts)
    refute: bool = False               # conservative transcript-grounded refutation pass on/off


# A small default grid: two models, RAG off vs on. Expand for the real comparison.
DEFAULT_CONFIGS: tuple[EvalConfig, ...] = (
    EvalConfig(name="gpt-4o-mini / no-RAG", reasoning_model="gpt-4o-mini"),
    EvalConfig(name="gpt-4o-mini / PubMed", reasoning_model="gpt-4o-mini", use_pubmed=True),
    EvalConfig(name="gpt-4o / no-RAG", reasoning_model="gpt-4o"),
    EvalConfig(name="gpt-4o / PubMed", reasoning_model="gpt-4o", use_pubmed=True),
)

# The patient simulator. Held FIXED across every configuration on purpose: if the
# patient's model changed with the system's model, a result could not be
# attributed to the system under test. Set USE_LLM_PATIENT=False to fall back to
# the scripted answers (faster/cheaper, but it does not test the interview).
USE_LLM_PATIENT = True
PATIENT_MODEL = "gpt-4o-mini"


def _build_service(
    db: Database, config: EvalConfig, gateway: "LLMGateway | None" = None,
) -> ConsultationService:
    # `gateway` may be injected (e.g. a SplitTierGateway that runs FAST-tier traffic
    # on a free local model and REASONING on the API). When None, build the usual
    # single-provider gateway from LLM_PROVIDER + the config's model choices.
    ensemble_gateway = None
    if gateway is None:
        models = {ModelTier.REASONING: config.reasoning_model}
        if config.fast_model:
            models[ModelTier.FAST] = config.fast_model
        gateway = make_gateway(models=models)  # provider from LLM_PROVIDER
        if config.ensemble_k > 1:
            # A sibling gateway at a higher temperature so the K differential samples
            # actually differ (self-consistency needs diversity). Same provider/models.
            ensemble_gateway = make_gateway(
                models=models, temperature=config.ensemble_temperature
            )

    retrievers = []
    if config.use_pubmed:
        # Imported lazily so a no-RAG sweep does not require httpx to be importable.
        from app.paths.diagnosis.pubmed import PubMedRetriever
        retrievers = [PubMedRetriever(max_results=config.pubmed_max_results)]

    store = ConsultationStore(db)
    guard = SafetyGuard(gateway)
    router = Router(LLMClassifier(gateway))
    kb_rerank = None
    if config.use_kb_fusion or config.use_kb_rerank:
        # Lazy import so a no-KB sweep does not require the KB file.
        from app.paths.diagnosis.kb_prior import KBReranker
        kb_rerank = KBReranker(mode="fuse" if config.use_kb_fusion else "rerank")
    milestone = Milestone(gateway, retrievers=retrievers, kb_rerank=kb_rerank,
                          node_timeout_s=settings.MILESTONE_NODE_TIMEOUT_S,
                          evidence_can_override=config.evidence_can_override,
                          build_report=config.build_report, lean=config.lean,
                          ensemble_gateway=ensemble_gateway, ensemble_k=config.ensemble_k,
                          ensemble_delay_s=config.ensemble_delay_s, refute=config.refute)
    router.register(DiagnosisPath(
        gateway, milestone=milestone,
        max_interview_iterations=config.max_interview_iterations,
    ))
    router.register(TreatmentPath(gateway))
    router.register(LabReviewPath(gateway))
    return ConsultationService(store=store, guard=guard, router=router)


async def run_config(
    config: EvalConfig,
    vignettes: tuple[Vignette, ...],
    *,
    patient_gateway: "LLMGateway | None" = None,
) -> EvaluationReport:
    """Run the whole vignette set under one configuration. If `patient_gateway` is
    given, the LLM patient simulator drives the interview; otherwise the scripted
    answers are used."""
    db = Database(":memory:")
    await db.connect()
    try:
        service = _build_service(db, config)
        factory = llm_patient_factory(patient_gateway) if patient_gateway else None
        harness = EvaluationHarness(service, ConsultationStore(db), responder_factory=factory)
        return await harness.run(vignettes)
    finally:
        await db.close()


async def compare(
    configs: tuple[EvalConfig, ...],
    vignettes: tuple[Vignette, ...],
    *,
    patient_gateway: "LLMGateway | None" = None,
) -> list[tuple[str, EvaluationReport]]:
    """Run every configuration over the same vignettes. Configurations run
    sequentially so latency measurements are not skewed by contention."""
    results: list[tuple[str, EvaluationReport]] = []
    for config in configs:
        logger.warning("Running config: %s", config.name)
        report = await run_config(config, vignettes, patient_gateway=patient_gateway)
        results.append((config.name, report))
    return results


def render_comparison(results: list[tuple[str, EvaluationReport]]) -> str:
    """Render the comparison grid as a fixed-width table (pure; unit-tested)."""
    header = (
        f"{'configuration':<26} {'N':>3} {'conv':>5} {'acc':>6} "
        f"{'ECE':>6} {'Brier':>6} {'lat(s)':>7}"
    )
    rule = "-" * len(header)
    lines = [header, rule]
    for name, report in results:
        lines.append(
            f"{name:<26} {report.n:>3} {report.converged:>5} "
            f"{_n(report.top1_accuracy):>6} {_n(report.ece):>6} "
            f"{_n(report.brier):>6} {_n(report.mean_latency_s):>7}"
        )
    return "\n".join(lines)


def _n(x: float) -> str:
    return "n/a" if x != x else f"{x:.3f}"


def _load_vignettes() -> tuple[Vignette, ...]:
    """
    Choose the evaluation set from the environment, so the same script runs a quick
    smoke test or the real benchmark with no code edit.

    `BENCHMARK=ddxplus` + `DDXPLUS_DIR=<release dir>` runs against DDXPlus — the
    external, peer-reviewed set that makes the numbers defensible. With nothing set it
    falls back to SAMPLE_VIGNETTES: fine to prove the wiring, but those are
    author-written and N=3, so metrics computed on them MUST NOT be cited.

    Env knobs: `DDXPLUS_PER_PATHOLOGY` (default 3), `DDXPLUS_SEED` (default 0),
    `DDXPLUS_NON_EMERGENT_ONLY` ("1"/"0", default "1": measure the diagnosis path on
    non-emergent cases; set "0" to include red-flags when evaluating the safety guard).
    """
    if os.environ.get("BENCHMARK", "").strip().lower() == "ddxplus":
        release_dir = os.environ.get("DDXPLUS_DIR")
        if not release_dir:
            raise SystemExit("BENCHMARK=ddxplus requires DDXPLUS_DIR=<release directory>.")
        from app.evaluation.benchmarks import load_ddxplus  # lazy: only when used
        per_path = int(os.environ.get("DDXPLUS_PER_PATHOLOGY", "3"))
        seed = int(os.environ.get("DDXPLUS_SEED", "0"))
        non_emergent = os.environ.get("DDXPLUS_NON_EMERGENT_ONLY", "1") != "0"
        # DDXPlus ships train/validate/test CSVs with different names; override which one.
        csv_name = os.environ.get("DDXPLUS_CSV")
        extra = {"patients_csv": csv_name} if csv_name else {}
        vignettes = load_ddxplus(
            release_dir, per_pathology=per_path, seed=seed, non_emergent_only=non_emergent,
            **extra,
        )
        logger.warning(
            "Benchmark: DDXPlus, %d vignettes (per_pathology=%d, non_emergent_only=%s)",
            len(vignettes), per_path, non_emergent,
        )
        return vignettes

    logger.warning(
        "Using SAMPLE_VIGNETTES (N=%d, author-written). Set BENCHMARK=ddxplus + "
        "DDXPLUS_DIR=... for defensible numbers; do not cite metrics on this set.",
        len(SAMPLE_VIGNETTES),
    )
    return SAMPLE_VIGNETTES


async def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    vignettes = _load_vignettes()

    # Reproducibility + cost. LLMs are nondeterministic: set LLM_TEMPERATURE=0 and run
    # this ≥3× per config, reporting N with every metric. Cost scales with
    # configs × vignettes × calls-per-consultation (~20 LLM calls/consult, rough).
    if settings.LLM_TEMPERATURE != 0:
        logger.warning(
            "LLM_TEMPERATURE=%s (not 0) — results will not be reproducible; "
            "set LLM_TEMPERATURE=0 for the cited run.", settings.LLM_TEMPERATURE,
        )
    logger.warning(
        "Sweep: %d configs × %d vignettes (~%d LLM calls, order-of-magnitude).",
        len(DEFAULT_CONFIGS), len(vignettes), len(DEFAULT_CONFIGS) * len(vignettes) * 20,
    )

    patient_gateway = None
    if USE_LLM_PATIENT:
        # One fixed patient model, shared by every configuration.
        patient_gateway = make_gateway(models={
            ModelTier.FAST: PATIENT_MODEL,
            ModelTier.REASONING: PATIENT_MODEL,
        })

    results = await compare(DEFAULT_CONFIGS, vignettes, patient_gateway=patient_gateway)
    print()
    print(render_comparison(results))
    print()
    for name, report in results:
        print(f"=== {name} ===")
        print(report.render())
        print()


if __name__ == "__main__":
    asyncio.run(main())
