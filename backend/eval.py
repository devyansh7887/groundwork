"""
eval.py — Groundwork Accuracy Benchmark Harness

Estimates reference coverage by heuristic matching. Prediction precision
requires independent labels for each atomic prediction and is unscored here.

Ground truth file format (backend/ground_truths/<name>.json):
  {
    "repo_url": "https://github.com/encode/starlette",
    "facts": [
      {"fact": "Contains the Starlette application class", "expected_file": "starlette/applications.py"},
      ...
    ]
  }

Usage:
  cd backend
  python eval.py
"""

import json
import asyncio
import re
import sys
import os
from pathlib import Path
from typing import Optional

# ── LLM import — Groq only, never Gemini ──────────────────────────────────────
try:
    from langchain_groq import ChatGroq
    from langchain_core.messages import HumanMessage
    from pydantic import BaseModel, Field

    class EvalMatch(BaseModel):
        match: bool = Field(description="True if the claim covers the fact.")
        reasoning: str = Field(description="One sentence why.")

    GROQ_AVAILABLE = bool(os.getenv("GROQ_API_KEY"))
except ImportError:
    GROQ_AVAILABLE = False

# ── Pipeline import ────────────────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))
from main import _run_and_cache


# ─────────────────────────────────────────────────────────────────────────────
# Tier 1: Deterministic keyword judge — zero LLM calls
# ─────────────────────────────────────────────────────────────────────────────

def _extract_keywords(fact: str) -> list[str]:
    """Pull key nouns/class names from a fact string for keyword matching."""
    # Grab CamelCase identifiers (class names) and quoted names
    camel = re.findall(r'\b[A-Z][a-zA-Z0-9]+\b', fact)
    # Grab any word in backticks or quotes
    quoted = re.findall(r'[`"\'](\w+)[`"\']', fact)
    # Also grab any word longer than 5 chars that isn't a stop word
    stops = {"Contains", "Defines", "Handles", "Provides", "Implements",
              "class", "classes", "module", "function", "method", "the"}
    content_words = [
        w for w in re.findall(r'\b\w{5,}\b', fact) if w not in stops
    ]
    return list(set(camel + quoted + content_words))


def deterministic_match(fact: str, expected_file: str, claims: list[dict]) -> Optional[bool]:
    """
    Returns True/False if we can decide without an LLM, None if ambiguous.

    Rules:
      - If NO verified claim cites the expected file at all → False (definitive miss)
      - If a verified claim cites the expected file AND contains ≥1 fact keyword → True
      - Otherwise → None (defer to LLM judge)
    """
    keywords = _extract_keywords(fact)

    file_matched_claims = [
        c for c in claims
        if c.get("status") in ("Verified", "Inferred") and expected_file == c.get("cited_file")
    ]

    if not file_matched_claims:
        return False  # File not cited at all — definitive miss

    for claim in file_matched_claims:
        claim_text = claim.get("claim", "").lower()
        if any(kw.lower() in claim_text for kw in keywords):
            return True  # Keyword hit in matching file — definitive match

    return None  # File exists in claims but no keyword match — ask LLM


# ─────────────────────────────────────────────────────────────────────────────
# Tier 2: Groq LLM judge — only called for ambiguous cases
# ─────────────────────────────────────────────────────────────────────────────

def _get_groq_judge():
    """Returns a structured-output Groq LLM. Raises if unavailable."""
    if not GROQ_AVAILABLE:
        raise RuntimeError("GROQ_API_KEY not set. Set it in backend/.env to enable LLM judging.")
    llm = ChatGroq(model="mixtral-8x7b-32768", temperature=0.0)
    return llm.with_structured_output(EvalMatch)


def llm_judge(fact: str, expected_file: str, claims: list[dict], judge_llm) -> bool:
    """Call Groq to semantically judge ambiguous cases."""
    candidates = [
        c for c in claims
        if c.get("status") in ("Verified", "Inferred") and expected_file == c.get("cited_file")
    ]
    if not candidates:
        return False

    prompt = (
        f"Expected Ground Truth Fact: {fact}\n"
        f"Expected File: {expected_file}\n\n"
        f"Candidate Claims from the pipeline:\n"
    )
    for c in candidates:
        prompt += f"  - Claim: {c['claim']}\n    File: {c['cited_file']}\n"
    prompt += (
        "\nDoes ANY of the above claims semantically satisfy the expected fact "
        "AND correctly cite the expected file? Answer with a JSON object."
    )

    try:
        res = judge_llm.invoke([HumanMessage(content=prompt)])
        return res.match
    except Exception as e:
        print(f"  [!] Groq judge error: {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

async def evaluate_repo(gt_file: Path, judge_llm) -> dict:
    """Run evaluation for a single ground truth file."""
    with open(gt_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Support both old format (plain list) and new format (dict with repo_url)
    if isinstance(data, list):
        facts = data
        # Infer repo URL from filename as fallback
        name_map = {
            "starlette": "https://github.com/encode/starlette",
            "click":     "https://github.com/pallets/click",
            "kleur":     "https://github.com/lukeed/kleur",
        }
        repo_url = name_map.get(gt_file.stem)
        if not repo_url:
            print(f"  [!] Cannot infer repo URL for {gt_file.name}. Add a 'repo_url' field to the JSON.")
            return {}
    else:
        facts = data.get("facts", [])
        repo_url = data.get("repo_url")
        if not repo_url:
            print(f"  [!] Missing 'repo_url' in {gt_file.name}. Skipping.")
            return {}

    print(f"\n{'='*60}")
    print(f"Evaluating: {repo_url}")
    print(f"Ground truth facts: {len(facts)}")

    # Load from cache — never re-runs the pipeline if cached
    state = await _run_and_cache(repo_url, None, "technical", force_refresh=False)
    all_claims = state.get("claims", [])
    candidates = [c for c in all_claims if c.get("status") in ("Verified", "Inferred")]
    print(f"Candidate claims: {len(candidates)} of {len(all_claims)}")

    covered = 0
    llm_calls = 0
    det_calls = 0

    for fact_obj in (facts if candidates else []):
        fact = fact_obj["fact"]
        expected_file = fact_obj["expected_file"]

        # Tier 1 — free deterministic check
        result = deterministic_match(fact, expected_file, candidates)

        if result is True:
            det_calls += 1
            print(f"  [+] DET  MATCH: {fact}")
            covered += 1
        elif result is False:
            det_calls += 1
            print(f"  [x] DET  MISS:  {fact}")
        else:
            # Tier 2 — Groq LLM judge for ambiguous cases
            if judge_llm:
                llm_calls += 1
                result = llm_judge(fact, expected_file, candidates, judge_llm)
                if result:
                    print(f"  [+] LLM  MATCH: {fact}")
                    covered += 1
                else:
                    print(f"  [x] LLM  MISS:  {fact}")
            else:
                print(f"  [?] SKIP (no LLM judge): {fact}")

    from analysis_contract import score_claims
    scores = score_claims(covered, len(facts), len(all_claims))
    print(f"Reference matches: {covered}/{len(facts)} | Precision: unscored")

    print(f"Det checks: {det_calls}  |  LLM calls: {llm_calls}")

    return {
        "repo": repo_url,
        "facts": len(facts),
        "candidates": len(candidates),
        "covered": covered,
        **scores,
        "llm_calls": llm_calls,
    }


async def main():
    gt_dir = Path(__file__).parent / "ground_truths"
    if not gt_dir.exists():
        print("No ground_truths/ directory found.")
        return

    gt_files = [f for f in gt_dir.glob("*.json") if f.name != "sample_repo.json"]
    if not gt_files:
        print("No ground truth files found in ground_truths/")
        return

    # Initialize Groq judge (optional — deterministic tier still runs without it)
    judge_llm = None
    try:
        judge_llm = _get_groq_judge()
        print("Groq LLM judge: ACTIVE (mixtral-8x7b-32768)")
    except RuntimeError as e:
        print(f"Groq LLM judge: DISABLED ({e})")
        print("Deterministic matching only — set GROQ_API_KEY to enable LLM fallback.\n")

    all_results = []
    for gt_file in sorted(gt_files):
        result = await evaluate_repo(gt_file, judge_llm)
        if result:
            all_results.append(result)

    if len(all_results) > 1:
        print(f"\n{'='*60}")
        print("SUMMARY TABLE")
        print(f"{'='*60}")
        print(f"{'Repo':<40} {'Coverage':>10} {'Precision':>10} {'LLM calls':>10}")
        print("-" * 72)
        for r in all_results:
            name = r["repo"].split("/")[-1]
            value = r["coverage"]
            label = "N/A" if value is None else f"{value:.1f}%"
            print(f"{name:<40} {label:>10} {'unscored':>10} {r['llm_calls']:>10}")


if __name__ == "__main__":
    asyncio.run(main())
