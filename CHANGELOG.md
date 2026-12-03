# Changelog

Notable changes to Northern Beaches Bus Watch (https://nbbuswatch.github.io).
Routine data updates aren't listed. Each release is tagged in git with its date (e.g. `v2026.12.04`).

Changes marked **Counting change** alter how a figure is worked out, so numbers before and
after that date may not be directly comparable. Those are also noted on the site under
"How this is measured".

## v2026.12.04: Baseline

The starting point for versioning. At this point the site tracks:

- Keolis (Region 8) cancellations, on-time running from the first stop, late anywhere on the route, longest waits, per-route figures
- CDC NSW (Region 14) Northern Beaches routes, tracked separately with the same method
- Comparison with other Sydney contract regions
- School services, excluded from all figures
- Fleet / "Find a bus" and depot tracking
- Facebook and Instagram: the 7am morning story, the 5:30pm daily post and the Monday 8am weekly post

Known issue: about 110–120 trips a day (around 3.5%) have no bus reporting on them and aren't
marked as cancelled. These currently count as on time. Separate counting of these "ghost buses"
is being looked into.
