# Count-catcher: independent replay of one public regression fixture

Johannes K. Fichte and Stefan Szeider's
[count-catcher preprint, arXiv:2610.36196v1](https://arxiv.org/abs/2610.36196v1)
(dated 26 October 2026) describes checking model-counting certificates to
obtain Lean theorems. This replay concerns **one small regression fixture in
the authors' artifact repository**, not a paper-wide result or execution of
their tool.

Exact author repository revision:
[`d2f6db13e111292fb5f9981f4d4b4184ab6bfcb8`](https://github.com/leansolving/count-catcher/tree/d2f6db13e111292fb5f9981f4d4b4184ab6bfcb8).

| Author artifact | Raw bytes | SHA-256 |
|---|---:|---|
| [nohint.cnf](https://github.com/leansolving/count-catcher/blob/d2f6db13e111292fb5f9981f4d4b4184ab6bfcb8/lean/test/data/nohint.cnf) | 41 | 057234d33bca330de7bcb272010633a339159fc178177d541f6b1f579fe9d4be |
| [CountValid.out](https://github.com/leansolving/count-catcher/blob/d2f6db13e111292fb5f9981f4d4b4184ab6bfcb8/lean/test/expected/CountValid.out) | 1679 | e61901b87cebd6a494c9ec3ee239eef1af9a465d7f20a920fb73d4f2cdd582a6 |
| [CountValid.lean](https://github.com/leansolving/count-catcher/blob/d2f6db13e111292fb5f9981f4d4b4184ab6bfcb8/lean/test/CountValid.lean) | 1449 | 2b99453d62660820faf972f3cdf74507ad8b80cfc4f89cebc6f07d080f683364 |

These independently fetched raw-file digests match all three corresponding
entries of the authors' [MANIFEST](https://github.com/leansolving/count-catcher/blob/d2f6db13e111292fb5f9981f4d4b4184ab6bfcb8/MANIFEST).
The named test `nohint` is declared in CountValid.lean, with an independent
expected-output file reporting 196 models over 8 Boolean variables.
That is an author-reported expected value, not evidence that we ran Lean.

The repository's code is offered under
[Apache-2.0](https://github.com/leansolving/count-catcher/blob/d2f6db13e111292fb5f9981f4d4b4184ab6bfcb8/LICENSE)
(SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`)
with third-party-specific terms in
[NOTICE](https://github.com/leansolving/count-catcher/blob/d2f6db13e111292fb5f9981f4d4b4184ab6bfcb8/NOTICE)
(SHA-256 `90895c6f75f926b0e519e3e4c21c1febd813774acbcb1d8a5dd7d1c4a1a2d4aa`).
The preprint uses arXiv's nonexclusive distribution license. No upstream
source, raw clauses, certificate, binaries, or paper text are redistributed,
and no upstream software was executed. This is self-authored bounded
arithmetic and native AXIOM result evidence.

## Replay

After independently obtaining the exact two input artifacts from the authors'
revision and installing AXIOM, run without network:

```sh
python -B research/count-catcher-nohint-replay/replay.py \
  --cnf /path/to/nohint.cnf --expected /path/to/CountValid.out \
  | cmp - research/count-catcher-nohint-replay/report.json

AXIOM_NOHINT_CNF=/path/to/nohint.cnf AXIOM_NOHINT_EXPECTED=/path/to/CountValid.out \
  python -B -m unittest discover -s tests -p test_count_catcher_nohint.py -v
```

Actual replay on 26 December 2026, using the existing finite checker unchanged
from AXIOM main `e1a888ae2af082ae29163ebf8c600128800d34fa`, produced
[report.json](report.json), SHA-256
`3e2e77366d9c6893963e90bda0c72846663f005c0d22f655b0274c6a4c8817df`.
All three exact enumeration methods agreed:

- Direct Boolean bitmask evaluation over the complete 256-element universe:
  196 models.
- Independent inclusion-exclusion over falsifying assignment subcubes:
  first-, second-, and third-order intersection sums 80, 22 and 2, yielding
  256 - (80 - 22 + 2) = 196.
- Existing native finite integer grid: 256 domain, 196 applicable and satisfying,
  zero violating assignments. For each clause, the sum of its literal truth
  values is at least one, implemented as a signed linear assumption over
  Boolean coordinates with domain {0, 1}. Its conclusion is deliberately
  tautological, so the **applicable assignment count** is the model count;
  an ACCEPTED status by itself is not a count theorem.

The wrapper checks that the actual native count, the independent methods and
the separately sourced expected number agree. Existing native integer
single-value assertions then accept the expected 196 and reject the synthetic
adjacent false value 197, with exact counterexample 196. No model counting
backend, new profile, or proof format has been added. Each embedded native
report digest refers to the sorted, indented JSON with terminal newline
defined by the replay script, not a separate CLI output format.

Ordinary tests check synthetic clause mapping, an unconstrained variable,
an empty model set, malformed input, and native numeric comparator replay.
The optional actual external-source test reruns the real author fixture and
compares its full exact archived result. Because upstream raw files are not
vendored, ordinary tests alone do not recompute the actual CNF count.

Scope: this independently counts one small concrete CNF from the author
repository; it does not verify COUNT-CATCHER, CPOG/LRAT certificates, native
Lean evaluation, the author theorem, any competition benchmark, the entire
paper, or provenance authentication. The candidate is not admitted as
canonical scientific evidence.
