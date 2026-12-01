# Eco Energy Hub: component prototype and synthetic evaluation

Code accompanying the short paper:

> A. Sunilkumar, S. Neelima and F. Pallonetto, "Eco Energy Hub: Sybil-Resistant DAO Governance and
> Quadratic Execution for Localized Energy Communities," *IEEE Blockchain 2026* (IEEE Cybermatics
> Congress 2026), Montbéliard, France.

The paper proposes a governance design for energy communities. It combines service-point-bound
membership, non-transferable contribution credits, quadratic ballots and guardian-delayed execution.
It then evaluates where quadratic voting does and does not limit concentrated control. This repository
contains:

1. **A Solidity component prototype** (`contracts/`). It implements parts of the design and is **not**
   the complete protocol.
2. **The synthetic evaluation** (`simulations/eco_energy_evaluation.py`). It regenerates Table I, the
   boundary cases in Section V-A, Fig. 2 and Table II.

> **Status: research prototype.** The contracts are not audited, have known accounting gaps (listed
> below) and must not be used to govern real assets.

## Paper snapshot

The paper cites commit
[`4c952a2`](https://github.com/adarshsunil/eco-energy-dao-ieee/tree/4c952a29912d55463d888474dee729d291ffca30)
as reference [8]. The gas values in Table III of the paper are the local Hardhat reporter values in
`benchmarks/gas_report.txt` at that commit (Solidity 0.8.20, optimizer 200 runs). Later commits correct
documentation and add the evaluation code. They do not change contract logic.

## Repository layout

| Path | Contents |
|---|---|
| `contracts/CEToken.sol` | Non-transferable CET balance ledger with oracle-gated identity recording and minting |
| `contracts/GovernorQV.sol` | Proposal creation and quadratic vote recording with per-epoch spend tracking |
| `contracts/TimelockGuardian.sol` | 48-hour queue timestamps and a 3-of-5 guardian pause counter |
| `test/gas_benchmark.test.js` | Hardhat script that produced the archived gas observations |
| `benchmarks/gas_report.txt` | Archived hardhat-gas-reporter output (paper Table III) |
| `simulations/eco_energy_evaluation.py` | Synthetic evaluation (paper Sections IV-B, IV-C and V) |
| `simulations/results/` | Output of the evaluation: `results.json` and `fig2_sensitivity.png` |
| `simulations/qv_attack_simulation.py` | Earlier illustration: continuous square-root shares for the eight-member example (45.66%) |

## Reproducing the synthetic evaluation

```bash
pip install -r simulations/requirements.txt
python simulations/eco_energy_evaluation.py          # writes simulations/results/
```

It runs in a few seconds. The integer QV weight of a full-budget ballot is `floor(sqrt(c))`. Random
seeds start at `20261014`, and each stochastic condition has 1,000 replicates.

**How the output compares with the paper:**

| Result | Paper | This script |
|---|---|---|
| Table I, largest member (linear / integer QV / continuous) | 74.52 / 46.05 / 45.66% | identical |
| Abstention of the 1,000-credit member; two-largest coalition | 57.85%; 66.45% | identical |
| Two large actors at 30% each, N = 8 / 32 / 128 | 41.67 / 25.00 / 13.90% | identical |
| Fig. 2(a) concentration and Fig. 2(b) identity splitting (16 identities: 76.84%) | values as plotted | identical |
| Table II agreement (linear / integer QV / equal member / capped linear) | 74.74 / 84.92 / 100 / 85.25% | 74.66 / 84.41 / 100 / 84.77% |
| Fig. 2(c) heterogeneous budgets and Fig. 2(d) turnout | values as plotted | same shape; small sampling differences |

The deterministic results match exactly. The stochastic results come from a different random-number
stream than the run reported in the paper, so they differ by up to about 0.5 percentage points. The
ordering of the rules is unchanged. Re-running Table II with five other seeds gave integer QV
84.40–84.68% and capped linear 84.65–85.28%.

All results are attainable weights under the paper's assumptions: exogenous synthetic budgets and
preferences, and a fixed non-strategic ballot policy. They are not measurements from energy communities.

## Running the gas benchmark

```bash
npm install
npx hardhat test        # prints gas per call; writes benchmarks/gas_report.txt
```

These are local Hardhat execution-gas observations, not public-network fees. Any fix to the known gaps
below is expected to change them.

## Known limitations of the contracts

These match Section IV-A of the paper.

- **CEToken** records oracle-authorized identities and balances. It does **not** enforce SDP uniqueness,
  threshold (k-of-m) attestations or the contribution policy in Eq. (1). It is a custom
  non-transferable ledger and is **not** ERC-5192 compliant. The deployer is a bootstrap oracle.
- **GovernorQV** charges `votes^2` per call, so repeated small votes avoid quadratic pricing. It
  compares this unscaled cost with an 18-decimal CET balance, and `advanceEpoch()` has no access
  control. Ballots are positive only, and there is no snapshot, signed tally, distinct-member quorum
  or decision rule.
- **TimelockGuardian** stores a 48-hour queue timestamp and counts pause confirmations. It has no
  execute function, `queueTransaction()` has no access control, and it is not integrated with the
  governor. Its 3-of-5 pause is an on-chain counter, not a threshold-signature scheme.
- **Outside the code:** off-chain registration, meter data integrity and oracle fault tolerance
  are trust boundaries of the design and are not implemented or evaluated here.

## License

MIT. See [LICENSE](LICENSE).
