# Independent validation dataset intake

Place only an authorised, independent CSV here. Expected columns are documented in `scripts/backtest_nieve.py`. Do not commit raw restricted datasets to Git.

Minimum requested coverage: five complete snow seasons. The executable split holds out the latest season chronologically and uses earlier seasons for training baselines. At least two seasons are required to run the minimal split; five seasons are the target for a more credible evaluation.

Run:

```bash
python scripts/backtest_nieve.py --dataset /secure/path/observations.csv --output backtest-results.json
```

With no dataset, empty file, invalid schema, no independent accepted rows or insufficient seasons, the command exits non-zero with `dataset no disponible`. No metrics are emitted.
