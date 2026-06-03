# Analysis Replay Route Module Boundary

## Goal

Make the route module boundary match the runtime authority boundary:
`/api/analysis-runs` is DB-backed runtime authority, while
`/api/replay/analysis-runs` is artifact replay.

## Scope

- Move the replay router from `backend/routes/analysis_runs.py` to
  `backend/routes/analysis_replay.py`.
- Keep `AnalysisArtifactService` behind the replay route module.
- Keep `backend/routes/analysis_runs.py` free of artifact service imports,
  replay prefixes, and artifact write-mode guards.
- Update architecture docs and deletion candidate registry to record the module
  boundary.

## Non-Goals

- Do not delete `AnalysisArtifactService`.
- Do not remove `ANALYSIS_ARTIFACT_WRITE_MODE`.
- Do not add ActionGatePolicy, policy catalog, receipt replay, or artifact
  import/export replacements.

## Verification

- Source-boundary tests prove `analysis_runs.py` does not import artifact replay
  services and `analysis_replay.py` owns the replay surface.
- Artifact route tests prove replay reads and guarded writes still work.
- Runtime route tests prove `/api/analysis-runs` remains DB-backed under legacy
  artifact env values.
