"""Select a cohort without using a patch, outcome or difficulty."""

from bench import corpus

ROOT = corpus.ROOT / "docs/phase4"
COUNTS = {
    "django/django": 30,
    "astropy/astropy": 20,
    "matplotlib/matplotlib": 29,
    "scikit-learn/scikit-learn": 29,
}


def select(data):
    rows = []
    seen = set()
    for repo, count in COUNTS.items():
        remaining = count
        for case in sorted(
            data, key=lambda k: corpus.digest(("groundwork-4/" + k).encode())
        ):
            row = data[case]
            if row["repo"] != repo:
                continue
            query = row["problem_statement"]
            key = " ".join(query.lower().split())
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "case": case,
                    "repo": repo,
                    "sha": row["base_commit"],
                    "query_sha256": corpus.digest(query[:16000].encode()),
                }
            )
            remaining -= 1
            if not remaining:
                break
        if remaining:
            raise ValueError("insufficient unique tasks")
    return rows


if __name__ == "__main__":
    import json

    rows = select(corpus.dataset(offline=False))
    with (ROOT / "manifest.json").open("x") as f:
        json.dump(rows, f, indent=2)
        f.write("\n")
