"""Generate an accessible static chart from the checked-in issue counts."""

import json
from pathlib import Path

root = Path(__file__).parent
report = json.loads((root / "run/summary.json").read_text())
names = {
    "hybrid": "Hybrid",
    "lexical": "Lexical",
    "tfidf": "TF-IDF cosine",
    "bm25": "BM25 · sampled",
    "full_bm25": "BM25 · full tree",
}
n = report["n"]
print("""<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title description" viewBox="0 0 900 394">
<title id="title">Retrieval accuracy across five methods</title>
<desc id="description">Share of tasks with a changed Python file among the first three. Exact counts follow in the table.</desc>
<rect width="900" height="394" rx="16" fill="#111317"/>
<g font-family="system-ui, sans-serif" fill="#f7f7f8">
<text x="30" y="44" font-size="25" font-weight="650">How often did a changed file appear in the top three?</text>""")
print(
    f'<text x="30" y="75" font-size="17" fill="#bac0cc">{n} SWE-bench Verified tasks · Four repositories · Local retrieval</text>'
)
for i, (method, name) in enumerate(names.items()):
    y = 105 + i * 48
    hits = report["scores"][method]["hit3"]
    color = "#ff9b61" if i == 0 else "#839aba"
    print(f'<text x="30" y="{y + 20}" font-size="19">{name}</text>')
    print(f'<rect x="220" y="{y}" width="460" height="24" rx="4" fill="#272d36"/>')
    print(
        f'<rect x="220" y="{y}" width="{460 * hits / n:.2f}" height="24" rx="4" fill="{color}"/>'
    )
    print(
        f'<text x="705" y="{y + 20}" font-size="19">{hits}/{n} · {hits / n:.1%}</text>'
    )
print("""<text x="30" y="363" font-size="16" fill="#bac0cc">Each task counts once. Finding a file leaves diagnosis and repair untested.</text>
</g></svg>""")
