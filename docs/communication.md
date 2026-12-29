# Agent communication

Follows MAS chapter 2. Code: `shared/messaging.py`.

## Two ways, each for its own need

| What | Way | Why |
|---|---|---|
| Places, travel times, plan, weather | **Blackboard** (the graph state) | Large, needed by several agents, lasts the whole request |
| Vetoes, priorities, proposals, requests, answers | **Unicast messages** | One agent needs it, and it calls for a decision |

Rejected: **broadcast** (receivers would get messages they cannot use), **publish/subscribe** (the receivers are few and known), **stigmergy** (nothing needs to fade over time), **blackboard alone** (a value in shared memory cannot be refused).

## The seven questions

| Question | Answer for the messages |
|---|---|
| Addressing | One named receiver |
| Medium | Direct message |
| Persistence | Kept in the log of the plan |
| Timing | The sender's step ends; the receiver answers in its own step |
| Reliability | Delivered inside one process, not lost |
| Range | The agents of the graph, and the traveller |
| Cost | About 3 messages for a plan, 5 for a replan |

## Message format (after FIPA ACL)

`performative`, `sender`, `receiver`, `content`, `conversation_id`, `in_reply_to`, `message_id`, `protocol`, `language` (JSON), `ontology` (`zigzag-trip`).

**Performatives:** request, agree, refuse, inform, failure, propose, accept-proposal, reject-proposal, not-understood.

**Ontology** (same words, same meaning): place ids; times in minutes after midnight or `HH:MM`; travel in minutes; money in euros; diets from a closed list (`shared/schemas/trip.py`).

## Conversations

**Lock a place** (FIPA-Request)

1. traveller → guardian: `request` lock
2. guardian → traveller: `agree`, or `refuse` with the rule broken

**Plan a day**

1. guardian → recommender (or planner): `inform` vetoed places
2. recommender → planner: `inform` priorities
3. planner → validator: `propose` steps
4. validator → planner: `accept-proposal` or `reject-proposal`

**Repair** (when rejected)

1. validator → replanner: `request` repair, naming the places at fault
2. replanner → validator: `refuse` (only locked places are at fault), or `agree` then `propose`
3. validator: `accept-proposal` or `reject-proposal`. At most one repair request: the conversation is bounded

**React to an event** (FIPA-Request)

1. traveller → replanner: `request` (rain, closure, delay, disruption, edit)
2. replanner → traveller: `agree`, `refuse`, or `not-understood`
3. replanner → validator: `propose`
4. replanner → traveller: `inform` done, or `failure`

## Where the answer changes what happens

- The Planner orders places using the priorities **it received**.
- A refused lock is removed from the plan's locks.
- A refused repair or event stops the loop and leaves the plan unchanged.

## See it

`GET /v1/plans/{plan_id}/messages?format=text`

## Rules

- **Messages advise, they never control.** No agent sets another agent's result.
- **Safety never depends on a message.** The Validator re-checks every hard rule on the plan itself, whatever the Guardian said.

## Limits to state honestly

- The graph fixes who runs next: coordination is centralised. Agents decide *what* to answer, not *when* to act.
- No `reply-by` deadline: a message cannot be lost inside one process. It would be needed if agents ran as separate services. Calls to outside services do have timeouts.
- No negotiation (no Contract Net or auction): no task has several agents able to compete for it.
