"""Small, independently testable invariants for repository analysis."""
from hashlib import sha256


def cache_key(sha, mode):
    """Changing the analysis contract invalidates previous snapshots."""
    return "analysis-v2-" + sha256(f"{sha}:{mode}".encode()).hexdigest()


def exact_definition(graph, path, symbol):
    """A name match is never evidence of behaviour."""
    if not path or not symbol or path not in graph.get("files", []):
        return False
    return any(node.get("id") == f"{path}:{symbol}" for node in graph.get("nodes", []))


def score_claims(covered, references, predictions, labels=None):
    """Percentages. Labels must cover each atomic prediction independently."""
    if any(type(n) is not int or n < 0 for n in (covered, references, predictions)):
        raise ValueError("Counts must be nonnegative integers")
    if covered > references or (covered and not predictions):
        raise ValueError("Invalid reference match count")
    precision = None
    if labels is not None:
        if len(labels) != predictions or any(
            label not in ("supported", "contradicted", "insufficient") for label in labels
        ):
            raise ValueError("Expected one independent label per prediction")
        if predictions:
            precision = 100 * labels.count("supported") / predictions
    return {
        "coverage": 100 * covered / references if references else None,
        "precision": precision,
        "predictions": predictions,
    }
