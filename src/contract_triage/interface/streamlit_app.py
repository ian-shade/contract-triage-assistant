"""Streamlit demo - the 'Monday morning' interface a reviewer actually clicks.

    streamlit run src/contract_triage/interface/streamlit_app.py

Upload a contract (or pick a sample), and get the triage brief: risk rating, the
positions that need a human, and ready-to-paste redlines. Uses the real model if
ANTHROPIC_API_KEY is set, otherwise the offline stub (shown in the sidebar).
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make `contract_triage` importable when run via `streamlit run`.
_SRC = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import streamlit as st  # noqa: E402

from contract_triage.domain.models import ReviewBrief  # noqa: E402
from contract_triage.infrastructure.config.factory import build_pipeline  # noqa: E402
from contract_triage.infrastructure.documents.loader import FileDocumentLoader  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
SAMPLES = ROOT / "data" / "contracts"
BADGE = {"low": "🟢", "medium": "🟠", "high": "🔴"}
DOT = {"green": "🟢", "amber": "🟠", "red": "🔴"}


@st.cache_resource
def _pipeline():
    return build_pipeline()


def _render(brief: ReviewBrief) -> None:
    c1, c2, c3 = st.columns(3)
    c1.metric("Contract type", brief.contract_type.value.replace("_", " ").title())
    c2.metric("Risk", f"{BADGE[brief.risk_rating.value]} {brief.risk_rating.value.upper()}")
    c3.metric("Flags (R/A/G)", f"{brief.counts['red']}/{brief.counts['amber']}/{brief.counts['green']}")

    st.subheader("Needs a human")
    worklist = brief.items_for_human
    if not worklist:
        st.success("Nothing requires review - clear to proceed.")
    for flag in worklist:
        with st.expander(f"{DOT[flag.level.value]} {flag.field} — {flag.level.value.upper()}", expanded=True):
            st.write(f"**Found:** {flag.extracted_value}")
            st.write(f"**Standard:** {flag.expectation}")
            st.caption(flag.rationale)

    if brief.redlines:
        st.subheader("Suggested redlines")
        for rl in brief.redlines:
            src = "from precedent" if rl.precedent_matched else "no precedent on file"
            st.markdown(f"**{rl.field}** ({rl.flag_level.value}, _{src}_) — {rl.issue}")
            st.code(rl.suggested_language.strip(), language="text")


def main() -> None:
    st.set_page_config(page_title="Contract Triage Assistant", page_icon="📄", layout="centered")
    st.title("📄 Contract Triage Assistant")
    st.caption("First-pass review for standard NDAs and order forms. A human stays in the loop.")

    pipeline, mode = _pipeline()
    st.sidebar.info(f"Engine: **{mode}**" + ("" if mode == "anthropic" else "  (offline stub — set ANTHROPIC_API_KEY for the LLM)"))

    samples = sorted(p.name for p in SAMPLES.glob("*.txt")) if SAMPLES.exists() else []
    choice = st.selectbox("Pick a sample contract", ["— upload your own —", *samples])
    uploaded = st.file_uploader("…or upload a .txt / .pdf", type=["txt", "pdf"])

    text, source = None, None
    if uploaded is not None:
        source = uploaded.name
        text = uploaded.read().decode("utf-8", errors="ignore") if uploaded.name.endswith(".txt") else None
        if text is None:
            tmp = ROOT / "_upload.pdf"
            tmp.write_bytes(uploaded.getvalue())
            text = FileDocumentLoader().load(str(tmp))
            tmp.unlink(missing_ok=True)
    elif choice != "— upload your own —":
        source = choice
        text = (SAMPLES / choice).read_text(encoding="utf-8")

    if text and source and st.button("Triage", type="primary"):
        brief = pipeline.run(text=text, source_name=source)
        _render(brief)
        with st.expander("Raw contract text"):
            st.text(text)


main()
