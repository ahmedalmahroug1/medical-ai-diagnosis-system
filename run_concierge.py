"""
run_concierge.py
----------------
Interactive CLI to test the concierge as CONVERSATION OWNER (Stage A). You type as the PATIENT
(Arabic OR English). The concierge runs the interview itself — it consults the CDSS reasoning
engine (ReasoningFacade) for the differential + a suggested question + sufficiency, but decides
the flow and composes its own questions, and keeps going until BOTH it and the engine agree the
interview is complete (then it bridges to the system — Stage B will present the diagnosis/report).

Small talk is handled by the concierge and never reaches the engine. The SafetyGuard is disabled
at runtime (documented future layer). Type 'exit' / 'quit' / 'خروج' to leave.

    set OPENAI_API_KEY=...
    set LLM_TEMPERATURE=0
    set PYTHONUTF8=1
    set CONCIERGE_MODEL=gpt-4o      (optional; concierge reasoning — defaults to gpt-4o; fast tier gpt-4o-mini)
    set CDSS_MODEL=gpt-4o          (optional; reasoning engine — defaults to gpt-4o; fast tier gpt-4o-mini)
    python run_concierge.py
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys

sys.path.insert(0, ".")
# SafetyGuard is disabled at runtime in this architecture (documented future layer).
os.environ.setdefault("ENABLE_SAFETY_GUARD", "false")

from app.concierge import ConciergeAgent, ReasoningFacade
from app.llm.base import ModelTier
from app.llm.factory import make_gateway

# Two tiers: a fast model for the conversation (extraction/question phrasing) and a capable model
# for the medical reasoning. gpt-5.4 is slow (~3.5s/call) so it is not the default.
CONCIERGE_FAST = os.environ.get("CONCIERGE_MODEL_FAST", "gpt-4o-mini")
CONCIERGE_REASONING = os.environ.get("CONCIERGE_MODEL", "gpt-4o")
CDSS_FAST = os.environ.get("CDSS_MODEL_FAST", "gpt-4o-mini")
CDSS_REASONING = os.environ.get("CDSS_MODEL", "gpt-4o")


async def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s: %(message)s")

    concierge_gw = make_gateway(models={
        ModelTier.FAST: CONCIERGE_FAST, ModelTier.REASONING: CONCIERGE_REASONING})
    cds_gw = make_gateway(models={
        ModelTier.FAST: CDSS_FAST, ModelTier.REASONING: CDSS_REASONING})
    facade = ReasoningFacade(cds_gw)
    agent = ConciergeAgent(facade=facade, gateway=concierge_gw)

    print("=" * 64)
    print(f"Concierge as conversation owner — concierge: {CONCIERGE_REASONING} "
          f"(fast {CONCIERGE_FAST}), reasoning engine: {CDSS_REASONING} (fast {CDSS_FAST})")
    print("Type as the patient (AR/EN). 'exit' to quit.")
    print("=" * 64)
    print("\nRobot:", agent.greeting())

    while True:
        try:
            user = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if user.lower() in ("exit", "quit", "خروج"):
            break
        if not user:
            continue
        reply = await agent.respond(user)
        print(f"\nRobot: {reply}")
        if agent._complete:
            print("  [interview complete — Stage B would present the working diagnosis/report]")


if __name__ == "__main__":
    asyncio.run(main())
