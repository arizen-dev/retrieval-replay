# What to try next

[Run the comparison](README.md) or [trace a failure](docs/field-guide.md#trace-the-system). The preview checks first place, ranked coverage, required source sets, refusals and captured context. It includes a real local Haystack example and simulated ranking inputs for a matched hybrid comparison.

## Decisions for future work

| Observed problem | Next experiment | Keep the simpler route when |
| --- | --- | --- |
| Maintainers repeat the same investigation | Compare the CLI with their checklist on a fresh change. Give both the same captures, then check repair and voluntary reuse. | The checklist gives the same evidence with comparable effort. |
| Good candidates are absent | Compare chunk boundaries or encoders separately on a frozen corpus. Include recall, time and index size. | Fixing ingestion or scope restores the source. |
| Correct pages are present but required relationships are unclear | Compare a bounded graph traversal with an authorized SQL join. Check all endpoints, versions and supporting edges. | A join returns every required relationship within budget. |
| Repeated tuning creates regressions | Compare one configuration change at a time on development cases. Freeze the choice before a held-out check. | A fixed configuration meets the agreed requirements. |

Graph validation, automatic tuning and new adapters are proposed directions. This project makes no decision to deploy a change. No release date or stable Python API is promised.
