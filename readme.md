# Unity C# Git Diff Summarizer

A small CLI tool that compacts `git diff` output into an LLM-friendly summary for Unity projects.

It focuses on:
- C# scripts (`.cs`): new types and functions that received added code
- Unity assets (`.unity`, `.prefab`, `.asset`): `m_Name` changes (basic signal for renamed or changed objects)

## What it outputs

A compact text report with sections such as:

- `## NEW FILES` – files newly added to the repository
- `## NEW TYPES` – classes, structs, interfaces, or enums found in added lines
- `## FUNCTIONS` – grouped by file, showing parameter type lists and extracted keywords
- `## ASSETS` – `+ / - m_Name:` changes grouped per asset file

Keywords are extracted from added lines, with common noise words filtered out.

## Requirements

- Python 3.9 or newer
- `git` available in PATH (only required when the script runs `git diff`)

No third-party Python dependencies.

## Installation

Clone the repository and run the script directly:

    python unity_diff_summarizer.py --help

## Usage

### Summarize working tree changes (default: `git diff`)
    python unity_diff_summarizer.py

### Summarize staged changes
    python unity_diff_summarizer.py --staged
    python unity_diff_summarizer.py -s

### Pipe a diff (CI / custom diffs)
    git diff | python unity_diff_summarizer.py -

### Use a saved diff file
    python unity_diff_summarizer.py path/to/diff.txt

### Write output to a file

From staged changes:
    python unity_diff_summarizer.py --staged --output summary.txt

From a piped diff:
    git diff | python unity_diff_summarizer.py - --output summary.txt

From an input diff file:
    python unity_diff_summarizer.py path/to/diff.txt --output summary.txt

## Heuristics

- For `.cs` files, the script ignores:
  - empty lines
  - `#region` / `#endregion`
  - simple field declarations (heuristic)
- Functions are only reported when added lines exist in the hunk
- Function parameters are reduced to type names only
- Generic parameters are simplified (for example `<T>`)

## Asset Handling

- Unity assets are parsed lightly
- Only `m_Name:` additions and removals are reported
- Other serialized changes are intentionally ignored

## Limitations

- Not a full C# parser; uses regex and heuristics
- Complex refactors may be misidentified

- Asset summaries are name-change only

## Sample
```
=== UNITY DIFF SUMMARY ===

## NEW TYPES
  + enum EPatrolResume
  + class MovementAI

## FUNCTIONS
  [AILogicData.cs]
    UpdateModules(...) -> unit, detectionmodule, tickdetectionupdate
  [AITactics.cs]
    SkillWithPoints(...) -> game, startcoroutine, unit, #rythm
  [CautionMeter.cs]
    UpdateRadialGauge(...) -> need, multiplier, #need, #multiplier
    GaugeUpdate() -> gaugeupdate
    NotifyDetectionAI(oldState, m_CautionState) -> always, notify, detection, #always, #notify
    DecayCaution() -> decaycaution
    NotifyDetectionAI(...) -> setdetectionbehavioroncautionchanged
  [DetectionAI.cs]
    SetDetectionBehaviorOnCautionChanged(CautionMeter.ECautionState, CautionMeter.ECautionState, Vector3?) -> cautionmeter, case, search, #suspicion, #position
    OnCautionGoingUp(_newState, _lastSuspicionPosition) -> cautionmeter, case, search, #suspicion, #position
    OnCautionGoingDown(_newState) -> cautionmeter, case, search, #suspicion, #position
    OnCautionStay(_newState, _lastSuspicionPosition) -> cautionmeter, case, search, #suspicion, #position
    TickDetectionUpdate() -> cautionmeter, case, search, #suspicion, #position
    UpdateCautionFromDetection() -> cautionmeter, case, search, #suspicion, #position
    visuals(no caution) -> cautionmeter, case, search, #suspicion, #position
  [MovingAI.cs]
    index(default) -> patrol, point, resume, #patrol, #point
    TryMoveToRandomCell() -> trymovetorandomcell, loiter, vector, #loiter
    TryMoveToRandomCell(...) -> unit, unitgrid
    GetNextPatrolPoint(...) -> unit, getcell, current, #current, #position
    state(loitering, patrol, etc) -> unit, unitgrid, summary, #summary, #patrol
    ResumePathing() -> unit, unitgrid, summary, #summary, #patrol
    PausePathing() -> unit, unitgrid, summary, #summary, #patrol
    beginning(index) -> unit, unitgrid, summary, #summary, #patrol
    ResetPathing() -> unit, unitgrid, summary, #summary, #patrol
    FromClosest(nearest) -> unit, unitgrid, summary, #summary, #patrol
    FromPaused(continue from paused) -> unit, unitgrid, summary, #summary, #patrol
    MoveToPosition(...) -> unit, unitgrid, value
  [AIController.cs]
    MovementAI() -> movement, serializefield
    Update(...) -> tickdetectionupdate
    FixedUpdate() -> fixedupdate, battlesys, isinstrategymode
  [Prop.cs]
    CalculateOccupiedCellsAfterSnap(...) -> debug, logwarning, prop
  [Unit.cs]
    IsOpponentOf(...)
    GetMovePaths(...) -> highlightsys, gethighlightedcellsbytype, highlighttype, #selected, #move
    AttackTargetIE(Actor, bool, MovesetData) -> attacktarget, actor, movesetdata
    OnBattleStarted() -> onbattlestarted
    OnStrategyModeEnded() -> ismovementenabled, movementmodule, unitgrid, #resume, #any
    movement(loitering/patrol) -> ismovementenabled, movementmodule, unitgrid, #resume, #any
  [BattleSys.cs]
    CategorizeUnitsForBattle(...) -> unit, onbattlestarted
    OnUnitEnterBattleRadius(...) -> unit, onbattlestarted
    SetDetected() -> isinbattle, sure, made, #isinbattle, #sure
    EndStrategyMode(...) -> onstrategymodeended
  [WorldTurn.cs]
    DoWorldTurnIE(...) -> unit
  [HighlightSys.cs]
    GetHighlightedCellsByType(HighlightType) -> list, vector, gethighlightedcellsbytype
    GetHighlightedCells() -> list, vector, gethighlightedcells, #call, #cells
  [MoveTargetingInputLayer.cs]
    OnActivate(...) -> battlesys, turningunit
  [BattleUI.cs]
    print(attackRangeCells.Count) -> highlightsys, unit, clearhighlights, #unit, #attack
    StartCoroutine(UseAttackToActorIE(targetActor, useRythm) -> highlightsys, unit, clearhighlights, #unit, #attack
    SetModeSelectFacing(...) -> turningunit
    UseAttackToActorIE(Actor, bool) -> useattacktoactor, actor, yield, #decides, #confirms
    StartCoroutine(TurningUnit.AttackTargetIE(targetActor, useRythm, movesetData) -> useattacktoactor, actor, yield, #decides, #confirms
```
ChatGPT Summarize
```
Big picture

AI got a full patrol / loiter / resume system.
Detection + caution logic is now state-driven and reactive.
Movement, battle entry, and strategy mode are more tightly linked.

New

MovementAI class.
EPatrolResume enum (resume behavior control).

AI / Detection
CautionMeter now actively notifies DetectionAI on state changes.
DetectionAI reacts differently when caution goes up / down / stays.
Detection ticks are centralized (TickDetectionUpdate).
Suspicion positions are propagated properly.

Movement
Patrol, loiter, pause, resume, reset all formalized in MovingAI.
Resume can continue from paused or closest patrol point.
Random movement + loitering added.
Units re-enable movement correctly after strategy mode.

Battle flow
Units categorized and initialized on battle start.
Detection can force battle state (SetDetected).
Strategy mode end now resumes AI movement cleanly.
World turns integrate AI units better.

Combat / UI
Attack coroutine flow cleaned up.
Highlight queries generalized.

UI now clears and refreshes highlights more consistently.

Net result

AI behavior is more modular, resumable, and state-aware.
Detection → caution → movement → battle is now a clear pipeline.
```
