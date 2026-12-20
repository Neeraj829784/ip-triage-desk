# Development records

These notes track what was built, how it was checked, and which ideas are still open. The [project README](../../README.md) is the starting point for running the app.

| Record | What it covers |
| --- | --- |
| [Single-address lookups](single-lookups.md) | Local setup, address validation and the first reputation provider. |
| [Batch lookups](batch-lookups.md) | Scheduling, quota handling, comparison and CSV export. |
| [Evidence assessment](evidence-assessment.md) | Observation dates, source gaps, network listings and remaining work. |
| [Batch workflow verification](batch-verification.md) | Earlier browser checks, cache measurements and a synthetic walkthrough. |

The current dashboard has also been checked in Chromium with simulated responses at desktop and phone widths. In a separate manual lookup, the two reputation APIs returned usable findings and the app reported an expired DROP feed. The synthetic README screenshot is from the offline browser check.
