# Agentic Fraud Detection ( Remember the Attacker ) 
 
Multi-agent account takeover detection with shared memory on Meko.
Built for ContextCon, theme 3: Agentic fraud detection.

## The problem
An account takeover leaves a trail: a failed password, a reset, a small test charge, then a big payment.
If each agent sees only its own event, the trail is lost. Here the agents share it.

## Architecture
```mermaid
flowchart LR
    E[Event stream] --> L[Login agent<br/>rules]
    E --> T[Transaction agent<br/>Gemini]
    L -- risk signals --> M[(Meko memory)]
    M -- user and device history --> T
    K[(Meko knowledgebase<br/>fraud playbook)] --> T
    T -- confirmed fraud --> M
    T --> G[Policy rule:<br/>known fraud device = BLOCK]
    G --> D[Decision]
    D --> A[(Meko traces, tokens, artifact)]
```

## How Meko is used
| Feature | Use |
|---|---|
| Memory | Login signals and confirmed fraud patterns shared between agents |
| Knowledgebase | `playbook.md`, searched before each LLM decision |
| Conversation messages | Decision trace for every non-ALLOW event |
| Token tracking | Tokens of each LLM decision |
| Artifacts | Final audit report |

## Key scenario
`user_999` is attacked from a device (`EVT_201` to `EVT_204`). Later the same device is used on
`user_555` with a normal city and a small amount (`EVT_301`). It is blocked because of the fraud
remembered from the first account. In one run Gemini allowed it despite seeing that memory,
so a fixed policy rule now enforces the block.

## Results: with and without shared memory
One run of each mode on the same 23 synthetic events (5 attack events):

| | Memory OFF (baseline) | Memory ON |
|---|---|---|
| `EVT_204`: 95,000 takeover payment | STEP_UP_AUTH | **BLOCK** |
| `EVT_301`: same device, second account | ALLOW | **BLOCK** (policy rule) |
| Transactions blocked | 1 | 3 |
| Attack events flagged or blocked | 4 of 5 | 5 of 5 |
| False positives | 2 | 2 |
| Precision | 0.67 | 0.71 |
| Recall | 0.80 | 1.00 |

"Memory ON" includes the policy rule, which works only because memory supplies the device history.
A step-up counts as flagged.

False positives: a genuine login from a new city (`EVT_302`) and a step-up check on a genuine
large payment (`EVT_304`).

## Setup
    pip install -r requirements.txt
    cp .env.example .env    
    python generate_data.py
    python fraud_agents.py
    python fraud_agents.py --no-memory    # baseline without shared memory

## Limitations
- Small synthetic dataset, so the numbers are not a measure of real-world accuracy.
- The login agent is rule-based.
- A device name stands in for a real device fingerprint.
- LLM decisions can differ between runs, and Meko memory persists across runs.
- In the baseline, Gemini blocked `EVT_203` citing earlier account signals it had not been given,
  so its explanations need checking against the evidence.
  
## 🎥 Project Demo & Presentation

> ### ▶️ [Watch Full Project Walkthrough & Review on YouTube](https://youtu.be)
> *Click the link above to view the complete demo, architecture explanation, and live execution.*


> 👆 *Click the thumbnail above to watch the full project walkthrough and review.*





