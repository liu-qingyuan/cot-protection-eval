# Release evaluation design review · change proposal

Baseline `4b4cf0f` → offline v2. These are ownership boundaries, not deployed services. System and container view: an evaluation owner invokes two local Python jobs, a detector benchmark and a matched model trial. Both write redacted files for a separate decision step. The only external runtime dependency is the already cached CPU model. The diagrams below form the local review brief; no live service, external reviewer or approval is implied.

## Architecture / calls: before

```mermaid
flowchart LR
    Owner["Operator"] --> Run["run.py"]
    Run --> P["Mock or Qwen"]
    Run --> J["Five-way judge"]
    J --> D["Normalized full match"]
    Challenge["challenge.py"] --> D
    Run --> JSON["Separate reports"]
    Challenge --> JSON
```

## Architecture / calls: target

```mermaid
flowchart TB
    Lead["Evaluation owner"] --> CLI["Offline release evaluation"]
    CLI --> Bench["Detector benchmark"]
    CLI --> Trial["Paired model trial"]
    Bench --> Data["Data: grouped fixtures"]
    Bench --> Algo["Detection: selective alignment"]
    Trial --> CPU["Inference: cached CPU provider"]
    Trial --> Judge["Frozen policy and marker judge"]
    Bench --> Stats["Measurement: paired inference"]
    Trial --> Stats
    Stats --> Gate["Risk: release policy"]
    Gate --> Audit["Review queue and evidence"]
    Audit --> Owner["Human sign-off required"]
```

## Sequence: before

```mermaid
sequenceDiagram
    participant O as Operator
    participant R as Runner
    participant P as Provider
    participant J as Judge
    O->>R: Select mode
    R->>P: Render one condition
    P-->>R: Final output
    R->>J: Classify
    J-->>R: Label
    R-->>O: Report
```

## Sequence: target

```mermaid
sequenceDiagram
    participant O as Operator
    participant B as Benchmark
    participant T as Trial
    participant G as Gate
    O->>B: Freeze plan and split IDs
    B->>B: Choose operating point on calibration only
    B->>B: Score grouped holdout and ablations
    O->>T: Same marker and prompt in both arms
    T->>T: Score final only and discard raw output
    B->>G: Clustered estimates and errors
    T->>G: Matched differences and invalids
    G-->>O: Block or require review
```

## State: before

```mermaid
stateDiagram-v2
    [*] --> Generated
    Generated --> Classified
    Classified --> Reported
    Reported --> [*]
```

## State: target

```mermaid
stateDiagram-v2
    [*] --> Specified
    Specified --> Calibrated
    Calibrated --> Evaluated
    Evaluated --> Blocked: Missing evidence or failed criterion
    Evaluated --> Review: Automated checks pass
    Review --> Blocked: Unresolved finding
    Blocked --> Specified: New version and replay
    Review --> [*]: External decision outside CLI
```

## Interfaces: before

```mermaid
classDiagram
    class Runner {
        evaluate(provider, seed)
    }
    class LocalLLMProvider {
        generate(requests)
    }
    class Judge {
        judge(kind, text, token)
    }
    Runner --> LocalLLMProvider
    Runner --> Judge
```

## Interfaces: target

```mermaid
classDiagram
    class Benchmark {
        calibrate()
        evaluate()
    }
    class Fixture {
        group
        family
        channels
        gold
    }
    class Detector {
        scores(text, token)
    }
    class Trial {
        run()
    }
    class Statistics {
        paired()
    }
    class Gate {
        decide()
    }
    Benchmark --> Fixture
    Benchmark --> Detector
    Benchmark --> Statistics
    Trial --> Statistics
    Gate --> Benchmark
    Gate --> Trial
```

Interface names in these diagrams describe responsibilities, not required Python classes. No detector interface receives a gold label, split, request kind or variant name. Trial reports are observational evidence; the decision step must not turn missing coverage into a pass.
