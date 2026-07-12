"""
tests/test_kb_rerank.py
-----------------------
Standalone tests for the KB re-ranking layer (app/paths/diagnosis/kb_prior.py).
Run from the project root:

    python -m tests.test_kb_rerank

No network: a tiny fake gateway returns canned present-symptoms.

What these prove:
  1. An in-KB hypothesis the symptoms strongly support is promoted above an in-KB
     hypothesis they do not — even when the LLM gave them equal confidence.
  2. An out-of-KB (open-world) hypothesis keeps its LLM confidence and is NOT
     penalised — a confident open-world dx still wins.
  3. When extraction yields no symptoms (e.g. a network failure), the order is
     returned unchanged (re-rank is a safe no-op, never a crash).
  4. Disease-name matching: paraphrases/abbreviations map; unrelated names do not
     (notably "measles" does NOT match the 3-letter "SLE").
"""
from __future__ import annotations

import asyncio

from app.core.state import Hypothesis
from app.paths.diagnosis.kb_prior import KBReranker, fuse_llm_rankings


class _FakeGW:
    """Duck-typed gateway: returns a fixed present-symptom set from extraction."""
    def __init__(self, present: list[str]) -> None:
        self._present = present

    async def complete_structured(self, *, system: str, user: str, model=None, **kw):
        return {"present": list(self._present)}


_RESP = ["productive_cough", "fever", "dyspnea", "crackles", "pleuritic_chest_pain", "chills"]


def _conditions(hyps):
    return [h.condition for h in hyps]


async def _run():
    rr = KBReranker()  # loads data/kb_curated.json (the 36)

    # 1. Two in-KB hypotheses, equal LLM confidence; symptoms favour Pneumonia.
    hyps = [Hypothesis(condition="GERD", confidence=0.5),
            Hypothesis(condition="Pneumonia", confidence=0.5)]
    out = await rr.rerank(_FakeGW(_RESP), "patient text", hyps)
    assert out[0].condition == "Pneumonia", _conditions(out)
    assert out[0].confidence > out[1].confidence, _conditions(out)

    # 2. Out-of-KB hypothesis (Migraine) with high LLM confidence is NOT overridden
    #    and keeps its confidence; the KB only blends the in-KB one.
    hyps = [Hypothesis(condition="Pneumonia", confidence=0.3),
            Hypothesis(condition="Migraine", confidence=0.9)]
    out = await rr.rerank(_FakeGW(_RESP), "patient text", hyps)
    assert out[0].condition == "Migraine", _conditions(out)
    mig = next(h for h in out if h.condition == "Migraine")
    assert abs(float(mig.confidence) - 0.9) < 1e-6, "out-of-KB confidence must be untouched"

    # 3. No symptoms extracted -> order unchanged (safe no-op).
    hyps = [Hypothesis(condition="GERD", confidence=0.5),
            Hypothesis(condition="Pneumonia", confidence=0.4)]
    out = await rr.rerank(_FakeGW([]), "patient text", hyps)
    assert _conditions(out) == ["GERD", "Pneumonia"], _conditions(out)

    # 4. Matching: paraphrases map; unrelated short collisions do NOT.
    assert rr.match("acute bronchitis") == "Bronchitis"
    assert rr.match("lung cancer") == "Pulmonary neoplasm"
    assert rr.match("HIV") == "HIV (initial infection)"
    assert rr.match("Migraine") is None
    assert rr.match("measles") is None          # must NOT match "SLE"

    # 5. FUSION — top-1 protection: the LLM's confident #1 stays #1 even when the KB
    #    ranks a rival first (the demotion failure mode that made RAG hurt).
    fz = KBReranker(mode="fuse")
    llm = [Hypothesis(condition="Lung cancer", confidence=0.6),
           Hypothesis(condition="Pulmonary embolism", confidence=0.3),
           Hypothesis(condition="Tuberculosis", confidence=0.2)]
    kb_rank = ["Tuberculosis", "Pulmonary neoplasm", "Pneumonia"]  # KB thinks TB #1
    fused = fz._fuse_ranks(llm, kb_rank)
    assert fz.match(fused[0].condition) == fz.match("Lung cancer"), _conditions(fused)

    # 6. FUSION — coverage: a KB-top condition the LLM never proposed is surfaced into
    #    the TAIL (helps top-k), without displacing the LLM's #1.
    llm2 = [Hypothesis(condition="Viral pharyngitis", confidence=0.5),
            Hypothesis(condition="Allergic rhinitis", confidence=0.3)]
    kb_rank2 = ["Acute otitis media", "Viral pharyngitis", "URTI", "Influenza"]
    fused2 = fz._fuse_ranks(llm2, kb_rank2)
    names = [h.condition for h in fused2]
    assert fz.match(names[0]) == fz.match("Viral pharyngitis"), names
    assert any(fz.match(n) == "Acute otitis media" for n in names), names

    # 7. FUSION — a KB-only candidate can NEVER outrank the LLM's #1 (w_kb < w_llm),
    #    so fusion is non-destructive to top-1 by construction.
    llm3 = [Hypothesis(condition="Migraine", confidence=0.9)]     # out-of-KB, confident
    kb_rank3 = ["Pneumonia", "URTI", "Influenza"]
    fused3 = fz._fuse_ranks(llm3, kb_rank3)
    assert fused3[0].condition == "Migraine", _conditions(fused3)

    # 8. ENSEMBLE fusion (self-consistency) — K identical samples return that ranking.
    one = [Hypothesis(condition="A", confidence=0.6),
           Hypothesis(condition="B", confidence=0.4),
           Hypothesis(condition="C", confidence=0.2)]
    fused_same = fuse_llm_rankings([one, one, one])
    assert [h.condition for h in fused_same] == ["A", "B", "C"], _conditions(fused_same)

    # 9. ENSEMBLE fusion — a consensus lead beats a confident ONE-OFF outlier: the
    #    variance-reduction property. Two samples agree on Pneumonia>Bronchitis; a
    #    third confidently proposes a lone Sarcoidosis. Fusion ranks the consensus
    #    first and sinks the outlier last despite its 0.99 confidence.
    s1 = [Hypothesis(condition="Pneumonia", confidence=0.6), Hypothesis(condition="Bronchitis", confidence=0.4)]
    s2 = [Hypothesis(condition="Pneumonia", confidence=0.55), Hypothesis(condition="Bronchitis", confidence=0.45)]
    s3 = [Hypothesis(condition="Sarcoidosis", confidence=0.99)]
    fused_maj = fuse_llm_rankings([s1, s2, s3])
    names = [h.condition for h in fused_maj]
    assert names[0] == "Pneumonia", names
    assert names[-1] == "Sarcoidosis", names

    # 10. ENSEMBLE fusion — degenerate inputs: empty -> empty; a single ranking keeps
    #     exactly its conditions (fusing the LLM with itself never adds/loses a name).
    assert fuse_llm_rankings([]) == []
    solo = fuse_llm_rankings([one])
    assert {h.condition for h in solo} == {"A", "B", "C"}, _conditions(solo)

    # 11. ENSEMBLE fusion — SYNONYM CONSOLIDATION. Three samples name the SAME disease
    #     three different ways ("Lung cancer" / "Pulmonary neoplasm" / "lung carcinoma")
    #     while a rival appears in only one. Without canonicalisation the synonym votes
    #     split three ways and the rival can win; with it the consensus disease leads.
    v1 = [Hypothesis(condition="Lung cancer", confidence=0.6), Hypothesis(condition="Pneumonia", confidence=0.5)]
    v2 = [Hypothesis(condition="Pulmonary neoplasm", confidence=0.55)]
    v3 = [Hypothesis(condition="lung carcinoma", confidence=0.5)]
    fused_syn = fuse_llm_rankings([v1, v2, v3])
    names_syn = [h.condition for h in fused_syn]
    assert fz.match(names_syn[0]) == "Pulmonary neoplasm", names_syn
    # the three synonyms collapsed to ONE entry (no duplicate lung-cancer buckets):
    lung_buckets = [n for n in names_syn if fz.match(n) == "Pulmonary neoplasm"]
    assert len(lung_buckets) == 1, names_syn

    print("test_kb_rerank: ALL PASS")


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
