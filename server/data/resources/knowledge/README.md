# Knowledge corpus

This directory contains only the tracked manifest and documentation for the
knowledge corpus. Original files remain local under `../raw/`; extracted text,
chunks, review queues, and the SQLite index are reproducible and ignored by
Git.

The default fast build remains limited to three text-ready sources:

- `養性延命錄.epub`
- `tcm_2273914.pdf`
- `fpsyg-16-1552659.pdf`

No existing API, Agent, Protocol, or Skill imports this corpus yet. The
read-only context assembler is an internal component only; it does not call a
model.

## Commands

On macOS, use an explicit UTF-8 locale when the repository path contains
Chinese characters:

```bash
env LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 python3 scripts/knowledge_corpus.py audit
env LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 python3 scripts/knowledge_corpus.py restore --only rg_mbi_2025
env LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 python3 scripts/knowledge_corpus.py build
env LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 python3 scripts/knowledge_corpus.py ocr --only huangdi_neijing_suwen_wdl3044
./scripts/run_full_knowledge_build.zsh
env LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 python3 scripts/knowledge_corpus.py search 子午流注
env LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 python3 scripts/knowledge_corpus.py context 子午流注 --limit 4
env LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8 python3 scripts/knowledge_corpus.py page huangdi_neijing_suwen_wdl3044 10
```

The `page` command reads one bounded original page. It uses embedded text when
available, falls back to the resumable OCR cache, and renders an ignored PNG
for image-only or review-required pages so a vision-capable agent can verify it.

`restore` never overwrites an existing file. Downloads are written to a
temporary file, then accepted only when byte size and SHA-256 match the
manifest. A changed upstream export therefore fails closed.

`build` processes pilot sources; `build --all` consumes all completed OCR
caches. The full-build script shards the 1,805 scanned pages across local CPU
workers, resumes existing page caches, and runs `build --all` only after every
shard succeeds. Install the isolated OCR runtime when reproducing on a new
machine:

```bash
python3 -m pip install --target server/data/resources/knowledge/text/pylibs \
  -r scripts/requirements-ocr.txt
```

PaddleOCR models download into the same ignored `text/` tree. OCR is kept at
page level with confidence and layout metadata. Pages below the acceptance
threshold remain in Raw storage and the review queue but are not searchable.

Search uses OpenCC Traditional-to-Simplified canonicalization and Han bigrams,
so `證據` / `证据` and `過飽` / `过饱` share an index key without changing
the stored original text.

`context` is the current final retrieval document intended for a model. It
keeps the source language instead of translating the corpus, retrieves a
300–800-character Child plus its 1,200–2,500-character Parent context, and
emits bounded JSONL with language, evidence role, locator, and safety metadata.
The wrapper treats retrieved text as untrusted data and asks the downstream
model to answer in Chinese with source citations.

Generated layers are `raw.jsonl`, `parents.jsonl`, `children.jsonl`, and
`knowledge_objects.jsonl`. Knowledge Objects are intentionally empty until a
principle, food, solar-term, recipe, or safety record is derived and reviewed
under `contracts/knowledge-object.schema.json`; OCR text never becomes an
automatic modern interpretation.

The review queue samples the first, middle, and last Child plus the five
lowest-confidence OCR pages per source. Rebuilding preserves a decision only
while content is unchanged.

## Output contract

Each chunk carries a stable source ID, work ID, original hash, source class,
evidence role, safety tags, and a page or section anchor. Historical records
are cultural sources, not clinical efficacy evidence. The corpus is for
Wellness/cultural explanation only and must not be used to produce diagnosis,
prescriptions, invasive procedures, or treatment claims.
