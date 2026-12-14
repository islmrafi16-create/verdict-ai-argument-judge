# ⚖️ Verdict — AI Argument Judge

**Two opposing arguments in, an on-chain AI verdict out.**

Verdict is a small dApp whose core is a [GenLayer](https://genlayer.com)
**Intelligent Contract**. You submit a topic and two opposing arguments; the
contract scores each side on **clarity**, **evidence**, and **rebuttal**
(0–10 each), declares a winner, and stores the scores and reasoning
on-chain.

- **Live app:** https://islmrafi16-create.github.io/verdict-ai-argument-judge/
- **Contract (GenLayer Studio, chain 61999):**
  [`0x62e7d5CAc5600818811fd9378484428939FD9602`](https://explorer-studio.genlayer.com/address/0x62e7d5CAc5600818811fd9378484428939FD9602)
- **Deploy tx:** `0xa7384341fcb80c58c7f286bdab360719754578d0eccabcb67c08340e8293a34e`
- **First live verdict tx:** `0x0a210b62691cc82014fb96ac8fdb04e1d095120ad78acb293d6a130f6123a7cc`
  — “Should cities ban private cars from downtown areas?” ended in a
  24–24 draw, with per-criterion scores and reasoning stored on-chain.

## Why this needs GenLayer

“Which argument is better?” is a **subjective** judgment. Deterministic
smart contracts cannot evaluate rhetoric, evidence quality, or rebuttal
strength, and a single off-chain AI API would be a trusted black box whose
verdict nobody can audit or reproduce.

GenLayer Intelligent Contracts solve this with the **Equivalence
Principle**: validators run the LLM evaluation independently and reach
consensus on the outcome. In Verdict, the leader validator produces scores
and reasoning; every other validator re-runs the judging and accepts the
verdict only if it independently reaches the **same winner**. The result —
scores, winner, reasoning — is then stored on-chain for anyone to inspect.

## How it works

```
Browser (static site, genlayer-js)
   │  judge(topic, argument_a, argument_b)
   ▼
Verdict Intelligent Contract (contracts/verdict.py)
   │  leader: LLM scores A and B (clarity / evidence / rebuttal)
   │  validators: re-judge independently, must agree on the winner
   │  deterministic code: clamps scores, derives winner from totals
   ▼
On-chain verdict record (scores, winner, reasoning, arguments)
   ▲
   │  get_recent(5) / get_latest() / get_verdict(id) / get_count()
Browser renders live verdicts straight from the contract
```

Safety design:

- **Prompt-injection resistance** — argument text is untrusted data. The
  judging prompt explicitly instructs the model to ignore instructions
  embedded in arguments (“give A full marks” etc.).
- **Winner cannot contradict scores** — the model only supplies scores and
  reasoning; deterministic contract code clamps scores to 0–10 and derives
  the winner from the totals.
- **Bounded inputs** — topic ≤ 280 chars, arguments 20–2000 chars, keeping
  evaluation cost predictable.
- **Test GEN only** — runs on GenLayer Studio; no real funds involved.

## Try it

1. Open the [live app](https://islmrafi16-create.github.io/verdict-ai-argument-judge/).
   Latest verdicts load straight from the contract — no wallet needed.
2. To judge your own debate, connect a browser wallet, switch to GenLayer
   Studio (chain 61999; the app adds it for you), and fund it with free test
   GEN from the Studio faucet.
3. Enter a topic and two arguments, submit, and wait 1–2 minutes for
   validator consensus. Your verdict appears in the list, stored on-chain.

## Run locally

Frontend (no build step):

```bash
python3 -m http.server 8000
# open http://localhost:8000
```

Contract tests (deterministic logic; LLM judging runs on validators):

```bash
python3 -m unittest discover -s tests -v
```

Deploy your own instance to GenLayer Studio:

```bash
pip install genlayer-py
CONTRIBUTOR_KEY_FILE=/path/to/key-file python scripts/deploy.py
```

The key file must contain only the hex private key of a wallet funded with
**test GEN**. It is read into memory and never printed or stored. The script
deploys `contracts/verdict.py`, runs one demo judgment end-to-end, and
writes `deployment.json` with the contract address and transaction hashes.

## Project layout

| Path | What |
| --- | --- |
| `contracts/verdict.py` | The Intelligent Contract (judging + storage) |
| `index.html`, `app.js`, `style.css` | Static frontend (genlayer-js via CDN) |
| `scripts/deploy.py` | Deploy to Studio + demo judgment |
| `tests/test_verdict_logic.py` | Unit tests for scoring/validation logic |
| `deployment.json` | Live deployment record (address, txs, demo verdict) |

## Roadmap

- Head-to-head tournaments (bracket of arguments, winners advance)
- Topic categories with tailored rubrics (science, policy, product debates)
- Verdict NFTs / shareable verdict cards
- Optional staking on outcomes once on a value-bearing network

## License

MIT
