# CRDT Algorithm Design Specification
## Multi-Device Chat History Synchronization

**Version:** 1.16  
**Document Type:** Problem and Requirements Specification + Algorithm Design Assignment  
**Intended Audience:** Algorithm designer  
**Required Technical Approach:** Conflict-free Replicated Data Types (CRDTs)

## Contents

- [Part I — Problem and Requirements Specification](#part-i--problem-and-requirements-specification)
  - [1. Problem Description](#1-problem-description)
  - [2. Objective and Scope](#2-objective-and-scope)
  - [3. Specification Conventions](#3-specification-conventions)
  - [4. Terminology](#4-terminology)
  - [5. System Model and Assumptions](#5-system-model-and-assumptions)
  - [6. Functional Requirements](#6-functional-requirements)
  - [7. Operation Semantics](#7-operation-semantics)
  - [8. Correctness Requirements](#8-correctness-requirements)
  - [9. Design Constraints and Design Freedom](#9-design-constraints-and-design-freedom)
  - [10. Efficiency Requirements and Objectives](#10-efficiency-requirements-and-objectives)
  - [11. Informative Examples](#11-informative-examples)
  - [12. Open Specification and Clarification Policy](#12-open-specification-and-clarification-policy)
- [Part II — Algorithm Design Assignment](#part-ii--algorithm-design-assignment)
  - [13. Design Objective](#13-design-objective)
  - [14. Requirements Analysis and Problem Discovery](#14-requirements-analysis-and-problem-discovery)
  - [15. Candidate Designs and Algorithm Construction](#15-candidate-designs-and-algorithm-construction)
  - [16. Correctness, Verification, and Optimization](#16-correctness-verification-and-optimization)
  - [17. Required Deliverables](#17-required-deliverables)
- [Part III — Verification and Acceptance](#part-iii--verification-and-acceptance)
  - [18. Acceptance Criteria](#18-acceptance-criteria)
  - [19. Evidence and Requirements Traceability](#19-evidence-and-requirements-traceability)
- [Part IV — Execution and Work Organization](#part-iv--execution-and-work-organization)
  - [20. Execution Protocol](#20-execution-protocol)
  - [21. Work Organization](#21-work-organization)

---

# Part I — Problem and Requirements Specification

## 1. Problem Description

User A uses the same account on multiple devices and has several independent conversations, each with another user. Each device maintains A's chat history for each conversation, including messages sent by both participants.

When another user sends a message to A, the external messaging system delivers the message to at least one of A's devices. When A sends a message from a device, the external messaging system accepts the message for delivery and provides the complete message record to the sending device. The external system may also deliver the message to other devices. The CRDT-based algorithm is responsible for synchronizing the message across A's devices after its initial acceptance.

Each conversation has an ordered message history, an unread count, and an independent reminder that the user can set or clear to mark the conversation for later attention. Opening a conversation clears its unread count by acknowledging all incoming messages currently visible on that device. While the conversation remains open, newly visible incoming messages are also acknowledged automatically. Closing the conversation ends automatic acknowledgement on that device. Users can also delete individual messages or clear a conversation's history; these changes apply across their devices.

Devices can perform local management operations while disconnected. The synchronization algorithm SHALL preserve the specified behavior under concurrent operations, delayed, duplicated or reordered delivery, and temporary network partitions.

## 2. Objective and Scope

### 2.1 Objective

Design a feasible and verifiable CRDT-based algorithm for multi-device chat history synchronization, and analyze its computational, storage, and communication costs.

The deliverable is a precise algorithm design suitable for independent implementation and verification.

### 2.2 In Scope

- One account A, its fixed set of N replicas (N ≥ 2), and its fixed set of K independent two-participant conversations (K ≥ 2).
- Local acceptance and synchronization of immutable messages sent by either participant.
- Opening and closing conversations, automatically acknowledging incoming messages while a conversation is open, and synchronizing unread states.
- Account-wide deletion of individual messages and clearing a conversation's history.
- Setting and clearing each conversation's reminder.
- Querying a conversation's history and state, and the list of conversation summaries.
- Asynchronous replica synchronization and safe management of retained information.

### 2.3 Out of Scope

- Other accounts' states, inter-account message transmission, and the mechanism that ensures initial delivery or successful external sending.
- Modification of message records and deletion affecting other accounts.
- Device-local deletion, cache and storage management, and physical or cryptographic erasure.
- Changes to the set of conversations or their participants, and cross-conversation transactions.
- Dynamic replica membership, first-login initialization, permanent storage loss, crash recovery, malicious replicas, and account security mechanisms.
- User-interface design.

Reconnection of an existing replica with retained state is in scope.

### 2.4 Abstraction Principle

All mandatory requirements apply to every valid execution history within the system model. Operation names describe business events and their effects; they do not prescribe software interfaces or internal operation granularity.

## 3. Specification Conventions

### 3.1 Normative Terms

| Term | Meaning |
|---|---|
| **SHALL / SHALL NOT** | A mandatory requirement or prohibition. |
| **MAY** | A permitted design choice; not a condition for acceptance. |
| **Optimization Objective** | A goal for comparing correct designs. Performance gains have no pass/fail threshold unless one is explicitly stated; analysis and evaluation are required under Sections 10 and 16.3. |
| **Informative Example** | An illustration of a general requirement; it is not an exhaustive specification. |
| **Assumption** | A condition defining the environment in which the requirements apply. |

Instructions in Parts II–IV specify required work; MAY marks optional work.

### 3.2 Time and Scope Conventions

- At the point an operation takes effect, its target set is determined from the originating replica's state immediately before that transition.
- A remote replica applies the original operation's effect rather than executing the user operation again.
- Requirements applying to every observable state also apply to intermediate states during synchronization, not only to converged states.
- Eventual guarantees hold under the progress assumptions in Section 5, with no fixed time limit.
- Unless stated otherwise, examples assume no additional relevant operations.

## 4. Terminology

| Term | Definition |
|---|---|
| **Replica** | A device that maintains the local state of A's specified conversations. |
| **Conversation** | A chat between A and another user, identified by a stable conversation identifier. |
| **Active Conversation** | The conversation currently open on a device. A device has at most one active conversation, or none. This state belongs to the device and is not synchronized. |
| **Message** | An immutable record containing a unique message identifier, conversation identifier, sender account identifier, content, and stable ordering key within its conversation. |
| **Incoming / Outgoing Message** | A message sent by the other participant to A / a message sent by A to the other participant. Both belong to the same conversation history. |
| **Admitted Message** | A message that at least one of A's replicas has accepted in full and stored durably. |
| **Message Acceptance** | A replica recording a message in its logical state through external delivery or synchronization. Retention of the complete record follows SR-06. |
| **Message Identifier** | A stable globally unique identifier for a message, never reused. |
| **Visible Message** | A message that the replica has accepted into its logical state, directly or through synchronization, and has not deleted. |
| **Logical Update** | The replicated effect of an accepted state-changing event, including its identity, target or arguments, and causal relations. Retransmission preserves the identity and effect. Separate acceptance events for the same message may have different causal histories, but their message-admission effects are idempotent by message identifier (SR-06). |
| **Incorporated Update** | A logical update that the replica has applied to its state, either explicitly or through equivalent summary information. Receiving a network packet alone does not apply the update. |
| **Observable State** | The logical account state returned by a replica's queries between state transitions. The local active conversation is not part of this account state. |
| **Target Set** | The message identifiers affected by an operation, determined under Section 3.2. |
| **Effective Deletion** | Permanent logical deletion of a message targeted by an accepted DeleteMessage or ClearHistory operation. |
| **Conversation Acknowledgement** | An account-wide effect that acknowledges specified incoming messages, produced by opening a conversation or by automatic acknowledgement while the conversation is active (FR-03). |
| **Unacknowledged Incoming Message** | A visible incoming message that has not been acknowledged by any acknowledgement update applied at the replica. |
| **Unread Count** | The number of unacknowledged incoming messages in a specified conversation at a replica. Outgoing messages do not contribute. |
| **Conversation Reminder** | A user-controlled, account-wide flag for a conversation, with two states: active and inactive. It marks a conversation for later attention independently of its unread count. |
| **Account-wide Logical Deletion** | Exclusion of target messages from A's logical history, with the effect propagated to every replica of A. |
| **Causal Precedence** | An update causally precedes another if they are distinct local updates accepted in that order at the same replica, or if a replica incorporates the first update before accepting the second as a local update. This relation is closed under transitivity. |
| **Concurrent Operations** | Operations for which neither causally precedes the other. |
| **Valid Execution History** | A sequence or partial order of events and communication steps permitted by the system model and operation preconditions. |
| **Convergence** | Replicas that have incorporated the same logical updates expose the same observable account state, including all conversation states; their internal representations need not be byte-for-byte identical. |

An update that makes a message visible causally precedes any automatic acknowledgement it triggers, including when both effects become observable in the same transition.

## 5. System Model and Assumptions

| ID | Assumption |
|---|---|
| A-01 | The system contains a fixed, finite set of N replicas, where N ≥ 2. Each replica has a unique, stable identifier. All replicas are initialized before the execution begins. |
| A-02 | All replicas belong to A and maintain the same fixed set of K conversations, where K ≥ 2. Every conversation has a unique stable identifier and a distinct other participant. A message belongs to exactly one conversation and its sender is one of that conversation's two participants. The participant mapping is fixed and available at every replica. |
| A-03 | Message identifiers are globally unique and never reused. A given identifier always refers to the same immutable message record. |
| A-04 | The external messaging system supplies complete valid immutable message records as described in Section 1 and a stable total order within each conversation. Deliveries may be repeated or out of order. Ordering keys need not be consecutive integers. The algorithm is responsible for replication from the time a message is admitted. The external system need not deliver it to every replica or retain it after admission. |
| A-05 | Replicas may independently accept externally provided records and perform locally valid management operations. Replicas need not be online simultaneously. |
| A-06 | Communication may experience arbitrary finite delay, duplication, reordering, temporary loss, and temporary network partitions. No fixed upper bound on delay or disconnection duration is assumed. |
| A-07 | For liveness, after a finite period of disruption, every pair of replicas remains reachable directly or through relays. Functioning replicas continue taking local and communication steps; continuously enabled processing tasks are eventually scheduled. If a fixed packet is transmitted infinitely often between reachable endpoints, infinitely many of those transmissions are eventually delivered. The synchronization algorithm is responsible for eventual incorporation under CR-02. |
| A-08 | Replicas are trusted and execute the specified algorithm. |
| A-09 | Replicas retain their state and the effects of accepted operations while disconnected. Records or payloads MAY be removed only if all requirements remain satisfied. |
| A-10 | Physical clocks are not assumed to be synchronized. Physical time SHALL NOT be relied upon to establish causal precedence or correctness of conflict resolution. |
| A-11 | Initially every replica knows the fixed conversation identifiers and their participants; all histories are empty, all acknowledgement and deletion effects are absent, and every conversation reminder is inactive. No conversation is initially active on any replica. |
| A-12 | Every functioning replica can perform local computation and access its retained state. Sufficient local resources are assumed for the finite executions under consideration. |

The designer SHALL state any additional assumptions required by the proposed algorithm. Assumptions that exclude executions permitted by this system model require approval as specification changes under Section 20.

## 6. Functional Requirements

### FR-01 — ReceiveMessage(m): Receive an Incoming Message

When a device receives a valid complete message record `m` sent to A by the other participant of a specified conversation, it SHALL durably accept the message. The resulting visible history and unread count SHALL satisfy CR-04 and CR-07.

### FR-02 — SendMessage(m): Record a Successfully Sent Message

After the external messaging system accepts a message from A to the other participant for delivery and provides its complete, valid record `m` to the sending device, that device SHALL durably accept the message. Its visible history and unread count SHALL satisfy CR-04 and CR-07.

### FR-03 — Opening and Closing a Conversation

**OpenConversation(c):** When the user opens conversation `c`, the originating replica SHALL make `c` its active conversation and acknowledge all incoming messages visible in `c` immediately before the operation takes effect. The local unread count of `c` becomes zero without changing its message history. Opening another conversation ends the active status of the previously active conversation on that device.

**CloseConversation(c):** **Precondition:** `c` is the originating replica's active conversation. The operation SHALL end its active status. Closing the conversation SHALL NOT reverse any acknowledgement or change the conversation's history, unread count or reminder by itself.

**Automatic acknowledgement:** While a conversation is active on a replica, each incoming message that becomes visible in that conversation, whether through external delivery or synchronization, SHALL be acknowledged in the same observable state transition. If an existing acknowledgement or one applied in that transition already covers the message, no additional acknowledgement is required. Otherwise, the replica SHALL produce a new local acknowledgement effect. If the conversation is no longer active when a message becomes visible, the message SHALL NOT be automatically acknowledged on that basis.

Disconnection or reconnection alone does not change the local active conversation. Acknowledgement effects, including those produced automatically, SHALL propagate to other replicas under SR-01.

### FR-04 — DeleteMessage(c, m): Delete a Single Message

**Precondition:** Message `m` belongs to conversation `c` and is locally visible immediately before the operation takes effect.

The replica SHALL remove message `m` from the visible history of the conversation without deleting other messages or changing their acknowledgement states.

### FR-05 — ClearHistory(c): Clear the Current Visible History of a Conversation

The operation SHALL delete exactly the messages visible in `c` immediately before it takes effect, including messages sent by A and acknowledged messages.

### FR-06 — SetReminder(c): Set a Conversation Reminder

**Precondition:** The reminder for `c` is inactive in the originating replica's observable state immediately before the operation takes effect.

The replica SHALL activate the reminder. The concurrent setting and clearing rules defined in SR-05 SHALL apply.

### FR-07 — ClearReminder(c): Clear a Conversation Reminder

**Precondition:** The reminder for `c` is active in the originating replica's observable state immediately before the operation takes effect.

The replica SHALL clear the reminder by cancelling the setting effects for `c` that causally precede the clearing operation, as specified by SR-05.

### FR-08 — Conversation Queries

`QueryConversation(c)` SHALL return the complete records of the visible messages of `c` in stable message order, the unread count, and the conversation reminder state (active or inactive). The returned history SHALL exclude messages whose deletion the replica has already applied.

`QueryConversationList()` SHALL return one summary per specified conversation, consisting of its identifier, unread count, and reminder state, including conversations with empty histories. The result is an unordered set of summaries. At the same observable state, each summary SHALL agree with the corresponding conversation query. Both queries SHALL leave the logical state unchanged.

### FR-09 — Local Operation Completion and Validity

Every locally valid management operation (FR-03–FR-07), query (FR-08), and acceptance of a complete valid external record already supplied locally (FR-01–FR-02) SHALL complete after finite local processing without remote acknowledgement.

Each local state-changing event (FR-01–FR-07) SHALL be a logical atomic transition over the replica's observable account state and device-local active conversation state, including any automatic acknowledgement required by FR-03. Preconditions SHALL be evaluated against the state immediately preceding the logical transition; target sets follow Section 3.2. A local logical update is accepted and applied in this transition, fixing its causal predecessors. The complete effect SHALL be observable before successful completion.

A remote logical update SHALL also take effect atomically, covering its entire original target set in the case of a bulk operation. Multiple complete updates MAY take effect in one observable transition. Transmission and internal processing MAY take multiple steps, but partial effects of a single logical update SHALL NOT be visible. If applying a remote update triggers automatic acknowledgement under FR-03, both effects SHALL become observable in the same state transition.

Local user operations SHALL satisfy their specified preconditions. Remote synchronization SHALL preserve the application effects of the original operations without re-evaluating their validity against the receiving replica's current state.

## 7. Operation Semantics

### SR-01 — Account-wide Scope

Conversation acknowledgement, logical deletion, and reminder effects SHALL propagate to all replicas of A under CR-02, subject to conversation isolation (CR-13).

### SR-02 — Observed-State Semantics

The acknowledgement effect of OpenConversation and the deletion effect of ClearHistory SHALL affect only the original target sets defined by FR-03 and FR-05. A receiving replica SHALL NOT recompute a target set from its own visible history.

A message outside the original target set SHALL NOT be acknowledged or deleted by that operation, even if its ordering key precedes a targeted message or it was created before the operation. Automatic acknowledgements produced under FR-03 are new local effects and do not extend the target set of an earlier opening operation or alter the original effect of a remote update.

### SR-03 — Equivalence of Clear and Individual Deletions

For the same fixed target set in one conversation, ClearHistory SHALL have the same final message-visibility effect as effective individual deletions of each message in that set. This equivalence concerns final visibility, not intermediate states, execution costs, or internal implementation. Each ClearHistory effect is incorporated atomically under FR-09.

### SR-04 — Independence of the Conversation Reminder

Setting or clearing a reminder SHALL NOT change message visibility, acknowledgement effects, or unread count. Message acceptance, conversation opening or closing, automatic acknowledgement, deletion, and history clearing SHALL NOT change the reminder. A reminder MAY be active when the unread count is zero or the history is empty.

### SR-05 — Concurrent Reminder Semantics

At a replica, an incorporated reminder-clearing operation SHALL cancel the setting effects for the same conversation that causally precede it. That clearing operation SHALL leave concurrent settings unchanged. The reminder SHALL be active if and only if at least one incorporated setting has not been cancelled.

### SR-06 — Message Replication Responsibility

All external message acceptance events (FR-01, FR-02, and optional delivery of outgoing messages to other replicas) SHALL preserve the immutable message identity. Different deliveries of the same message identifier refer to the same message, regardless of their event identities or causal histories. They SHALL NOT create additional message instances or cause a message to be counted as unread more than once (CR-03–CR-08).

Once a message enters the replicated system, the synchronization mechanism SHALL propagate the information needed for every replica to accept the message and apply the relevant management updates under CR-02. It SHALL NOT depend on the external messaging system delivering the message to every device or supplying it again later.

Every visible message SHALL have its complete record available locally (CR-04). A replica MAY record a message as accepted without its complete record only if the message has already been deleted at that replica or is deleted in the same observable state transition.

## 8. Correctness Requirements

All correctness requirements apply to every valid execution history under the system model.

### CR-01 — Strong Convergence

Any two replicas that have incorporated the same set of valid logical updates, including their identities and abstract causal relations, SHALL expose the same observable account state, including all conversation queries and the conversation list. This comparison includes locally produced automatic acknowledgement updates and excludes the device-local active conversation.

### CR-02 — Eventual Incorporation and Convergence

Under the communication, progress, and storage assumptions in Section 5, the synchronization protocol SHALL ensure that every accepted logical update eventually becomes incorporated by every replica, even if other valid updates continue to occur. Equivalent summary information sufficient to preserve the update's abstract effect MAY be used. The designer SHALL establish dissemination and processing progress rather than assume that updates reach all replicas.

If new logical updates cease and synchronization continues under those assumptions, all replicas SHALL eventually expose the same observable state.

CR-01 and CR-02 together express the required Strong Eventual Consistency (SEC) guarantee.

### CR-03 — Message Uniqueness and Membership

At every observable replica state, a message identifier SHALL occur at most once across all visible conversation histories. Every visible message SHALL belong to the conversation specified by its immutable record.

### CR-04 — Message Visibility and Preservation

In every observable replica state, a message SHALL be visible if and only if the replica has accepted it into its logical state and has not applied a deletion to it. Every visible message SHALL have its complete immutable record available locally under SR-06 and FR-08.

Under the progress assumptions, every admitted message that has never been targeted by an accepted deletion operation SHALL eventually be visible with its complete record at every replica. After updates cease and replicas converge, each conversation history SHALL contain exactly its admitted messages that no accepted deletion operation has targeted.

### CR-05 — No Resurrection

Once a replica applies an effective deletion to a message, that message SHALL remain invisible in every subsequent reachable observable state.

### CR-06 — Acknowledgement Correctness and Monotonicity

An incoming message SHALL be considered acknowledged at a replica if and only if an acknowledgement update produced under FR-03 and targeting that message has been applied at the replica. Such an update may result from opening a conversation or from automatic acknowledgement while the conversation is active. Once applied, the acknowledgement SHALL NOT be reversed.

### CR-07 — Conversation Unread Count Accuracy

At every observable replica state, a conversation's unread count SHALL equal the number of its visible incoming messages that have not been acknowledged by an update applied at that replica under CR-06. If a conversation is active on the replica, its unread count SHALL be zero.

### CR-08 — Duplicate-Delivery Safety

Incorporating the same logical update more than once SHALL have the same observable effect as incorporating it once, including when further valid updates are subsequently incorporated.

Repeated delivery of one update is distinct from repeated user invocations. Independent deliveries of the same message are governed by SR-06.

### CR-09 — Delivery-Order Independence

When the same set of logical updates has been incorporated, the final observable result SHALL be independent of their network delivery order.

If the algorithm requires causal dependencies to be satisfied, buffers updates, or imposes an incorporation order, it SHALL define how those conditions are obtained or enforced under the permitted network behavior.

### CR-10 — Sequential Correctness

In an execution with no concurrent logical updates, the algorithm SHALL exhibit the operation effects defined in Sections 6 and 7.

### CR-11 — Message Ordering Consistency

At every observable replica state, each conversation's visible history SHALL follow that conversation's stable total order supplied by the external messaging system and SHALL contain only its currently visible messages.

### CR-12 — Preservation of Accepted Local Operations

Synchronization SHALL NOT silently discard an accepted logical update. Its eventual observable effect is determined by the operation semantics, including cases in which a later deletion or reminder-clearing operation validly supersedes an earlier effect.

### CR-13 — Conversation Isolation

A logical update targeting one conversation SHALL NOT change the observable history, unread count, or conversation reminder of any other conversation. A communication may carry updates for several conversations. Applying those updates SHALL affect only the conversations targeted by the individual updates. Each conversation's behavior SHALL satisfy the same requirements regardless of interleavings with operations targeting other conversations. With respect to the previously active conversation, switching conversations changes only its local active status, not its replicated data.

## 9. Design Constraints and Design Freedom

### 9.1 Mandatory Constraints

| ID | Constraint |
|---|---|
| DC-01 | The core replicated data-management algorithm SHALL be based on CRDT principles. |
| DC-02 | To satisfy FR-09, the algorithm SHALL NOT require global locking, synchronized global barriers, or per-operation distributed consensus. |
| DC-03 | Conflict resolution SHALL NOT depend on a centralized authority assigning a definitive order to all local management operations, or approving those operations as a condition of their local completion. This restriction does not apply to external message transmission. |
| DC-04 | Correctness SHALL NOT depend on synchronized physical clocks or an assumed maximum network delay. |
| DC-05 | Merely invoking a third-party CRDT library SHALL NOT substitute for an explicit algorithm design and correctness argument. |

A centralized service MAY relay synchronization information, subject to DC-03 and SR-06.

### 9.2 Design Freedom

The designer MAY use, adapt, or compose existing CRDT constructions, or propose a new construction.

The following are intentionally unspecified: internal state representation, CRDT category, metadata representation, operation encoding, synchronization topology, merge or incorporation rules, dependency handling, query implementation, and resource optimizations.

## 10. Efficiency Requirements and Objectives

Correctness and safety are mandatory. Efficiency is an optimization objective subject to those requirements.

### 10.1 Required Analysis

| ID | Requirement |
|---|---|
| ER-01 | The design SHALL analyze the computational cost of local operations, queries, and the application of remote updates. |
| ER-02 | The design SHALL analyze synchronization communication costs, including initial synchronization, incremental updates, and reconnection after disconnection. Distinguish message payload bytes from metadata and protocol overhead, including retransmission costs. |
| ER-03 | Storage analysis SHALL distinguish complete visible message records, other retained message data, and additional algorithm metadata. Explain how the complete records of admitted, non-deleted messages remain available for replication without depending on retrieval from the external system, and under what conditions deleted payloads can be omitted or removed. |
| ER-04 | The design SHALL analyze metadata growth under repeated operations, synchronization cycles, and prolonged replica disconnection. |
| ER-05 | The design SHALL identify the conditions for safely removing historical information, or explain why safe removal cannot be guaranteed. |
| ER-06 | The design SHALL compare its costs with a clearly described reference approach under equivalent application semantics. If semantic differences prevent direct comparison, those differences SHALL be stated. |

The analysis SHALL define its complexity parameters and distinguish worst-case guarantees from workload-dependent or amortized behavior. Relevant parameters include replica count, conversation count, message count and size, number of accepted operations, conversation-opening and history-clearing target-set sizes, pending synchronization work, and retained metadata.

### 10.2 Optimization Objectives

- Reduce synchronization traffic compared with unnecessary full-history transmission.
- Reduce the cost and communication overhead of conversation opening and history clearing where feasible.
- Reduce redundant metadata and unnecessary retained data without losing required information.
- Maintain practical local-operation and query costs as conversation count and history size grow.

Quantitative claims SHALL identify their baseline and supporting evidence.

Efficiency SHALL inform candidate selection and subsequent design iterations. Under equivalent application semantics, prioritize relevant costs for growing histories, frequent conversation opening and clearing, duplicate message admission, and prolonged disconnection followed by reconnection. State the chosen priorities and trade-offs.

## 11. Informative Examples

These examples illustrate selected semantics and are non-exhaustive.

| ID | Execution | Expected result after relevant synchronization |
|---|---|---|
| EX-01 | A device clears its visible messages M1–M3 in conversation C1 while another device receives M4 in C1. | M1–M3 are invisible and M4 remains visible unless separately deleted. Other conversations are unaffected by the clear. |
| EX-02a | A phone opens C1 with five visible incoming messages. A computer not viewing C1 receives two additional incoming messages in C1, and they become visible on the phone through synchronization while C1 is still open there. | All seven messages are acknowledged. After the acknowledgement effects have synchronized, both devices have an unread count of zero for C1. C2 is unaffected. |
| EX-02b | A phone opens C1 with five visible incoming messages and then closes it. A computer not viewing C1 receives two additional incoming messages in C1, which become visible on the phone only after it has closed C1. No device opens C1 again. | The original five messages are acknowledged; the two additional messages count as unread. After synchronization, both devices have an unread count of two for C1. C2 is unaffected. |
| EX-03 | An earlier setting has activated the reminder in C1 on both devices. Device A clears it and then sets it again before Device B receives the clearing update. Device B still observes the reminder as active and clears it. Device A's new setting and Device B's clearing are concurrent. | After synchronization, the reminder remains active. After both devices have synchronized, a subsequent clear on a device that observes the effective setting deactivates the reminder. Reminder operations do not affect unread counts. |

## 12. Open Specification and Clarification Policy

### 12.1 Unspecified Implementation Details

The designer MAY choose unspecified technical details within the design constraints. Any choice that affects correctness, resource costs, or verification assumptions SHALL be documented and justified.

### 12.2 Missing or Ambiguous Application Behavior

Report only ambiguities, inconsistencies, omissions, or potentially unrealizable requirements that materially affect application semantics, feasibility, correctness, or verification. For each material issue, identify the affected requirements, explain the consequences or provide a counterexample, and propose a resolution with alternatives where applicable. Distinguish a proposed interpretation from an established requirement. Follow Section 20 for decisions and execution.

### 12.3 Scope Boundaries

Treat explicit scope boundaries as intentional unless they conflict with a mandatory requirement. Identify any out-of-scope dependency necessary to satisfy a mandatory requirement; keep optional extensions separate.

---

# Part II — Algorithm Design Assignment

## 13. Design Objective

Derive a CRDT-based algorithm satisfying Part I and produce the deliverables in Section 17.

Explain which techniques are established and which design decisions are specific to this problem.

## 14. Requirements Analysis and Problem Discovery

Before selecting a design:

1. Define the abstract state and operation semantics, referring to existing requirement IDs. Derive invariants and proof obligations, map them to verification methods, and distinguish safety, liveness and cost objectives.
2. Analyze material issues under Section 12.2. Support them with consequences, counterexamples or impossibility arguments; distinguish technical choices from business decisions requiring approval. Report when no material issues are found.
3. Independently examine interactions across operations and communication histories: causal dependencies, concurrency, delayed and duplicate delivery, different delivery and incorporation orders, and repeated disconnection and synchronization. Include two and three or more replicas, multiple conversations and both message directions. Extend the informative examples with other relevant histories within scope.

## 15. Candidate Designs and Algorithm Construction

### 15.1 Candidate Design Evaluation

Derive representative workloads and priorities from the usage patterns in Section 10. Compare materially different feasible approaches by state representation, incorporation mechanism, correctness argument, implementation complexity and computation, communication and long-term storage costs across those workloads. Identify dominant bottlenecks and establish a baseline with equivalent semantics.

Select an approach based on correctness and these costs. Justify higher costs in priority workloads by semantic requirements, system-model limits, specific cost trade-offs or correctness obstacles in alternative designs; identify feasible reductions for subsequent optimization. Greater modeling or proof effort alone is insufficient. Explain when alternatives would be preferable, or why they were rejected if only one approach is feasible.

### 15.2 Complete Algorithm Definition

The selected design SHALL define:

- State space, initial state, and the abstract meaning of internal state.
- Observable state and query functions.
- Preconditions and effects of every local operation.
- Representation and identity of logical updates.
- Remote update processing and merge or incorporation rules.
- Synchronization and progress mechanisms consistent with the network assumptions.
- Handling of duplicate, delayed, and reordered communication.
- Any required causal dependencies and how they are obtained or enforced.
- The CRDT construction used, its defining mathematical conditions, and why the design satisfies them.
- Any compression or cleanup mechanisms and their safety conditions.
- Precise pseudocode sufficient for implementation and independent verification, including the semantics of any library calls used for critical transitions.

## 16. Correctness, Verification, and Optimization

### 16.1 Correctness Argument

Provide a correctness argument for the mandatory properties in Part I: strong convergence, eventual incorporation and convergence under the stated progress assumptions, local completion, sequential correctness, and application-specific invariants. Explain preservation by local operations, remote incorporation and cleanup. Distinguish abstract properties from implementation invariants.

Also check design constraints and required analysis, verification and deliverables using appropriate evidence. Track all mandatory requirements, including those expressed in prose, separately from optimization objectives.

### 16.2 Verification Artifacts and Execution

Search for counterexamples using a syntactically valid TLA+ model and TLC configurations. A different machine-checkable formalism requires explicit approval.

- **Model correspondence:** Map algorithm transitions to model actions and observable state to checked properties. Represent delivery, incorporation, duplication, reordering and relevant disconnection/reconnection behavior.

  Explain abstractions, bounds, fairness assumptions and properties true by construction. For omitted mechanisms essential to safety or liveness, add focused model or refinement checks and explain how their results support the main abstraction; identify remaining gaps.

- **Exploration:** Nondeterministically explore enabled operations and communication interleavings, including concurrent updates with at least three replicas and multiple messages. Check applicable safety and liveness properties under explicit progress assumptions; use scenario regressions as a supplement.

  Cover both message directions, at least two conversations, opening/closing/switching, automatic acknowledgement through external delivery and synchronization, and conversation isolation. Use multiple configurations or component models as needed; show which of these interactions each covers.

- **Coverage and results:** Start with small exhaustive checks, then expand bounds to cover these interactions under Section 20. Record bounds, completed and incomplete runs, remaining coverage gaps and stopping reasons; distinguish exhaustive checks from simulation.

- **Meaningful checks:** Demonstrate that important actions, property antecedents and claimed interaction histories are reachable within the configured bounds.

  Use justified negative controls or deliberately faulty variants to test whether assertions detect relevant faults. Preserve the required semantics and explain any changes to properties or fairness assumptions.

- **Execution and repair:** Run TLC when available. Record its version, exact commands, configurations, properties, raw output and counterexample traces. Report unavailable tools or failed executions as blockers and leave their claims unverified.

  Classify failures as algorithm defects, model/abstraction defects, tool failures or specification issues. Retain counterexamples, repair technical defects within scope, and rerun affected checks and regressions.

An executable Python reference model and property-based tests (e.g., Hypothesis) MAY supplement the formal model. Record commands, seeds or other reproduction instructions, and actual results for tests executed.

### 16.3 Efficiency Analysis and Optimization

Complete Section 10's analysis and the optimization process below.

1. **Establish a baseline.** Complete the required correctness work and satisfy mandatory design constraints before optimization.

   Discuss centralized or snapshot-based alternatives where relevant to Section 10's cost comparison. For measurements, record the environment and reproduction procedure; label theoretical results accordingly.

2. **Evaluate improvements.** Prioritize the bottlenecks that dominate computation, communication or long-term storage in representative workloads under Section 10.

   Develop and implement justified feasible improvements in the specification/pseudocode, compare costs and record affected requirements and trade-offs. For each remaining major bottleneck, explain the alternatives investigated and apply Section 15.1's criteria to justify retaining the current design.

3. **Reverify and decide.** After local checks, assess the change against all mandatory requirements. Update affected arguments, models and tests, and run established correctness regressions. Explain why retained evidence still applies, including unchanged model abstractions.

   If correctness or a design constraint fails, repair or revert and reverify before continuing optimization; reassess costs after repairs.

   Retain a change when both correctness evidence and cost comparisons support it; otherwise retain the verified baseline and record the rejected attempt and evidence.

Before submitting a final candidate, complete mandatory work and required verification coverage. Improve major bottlenecks or justify their retention against evaluated alternatives under Section 15.1's criteria. Handle interruptions under Section 20.

## 17. Required Deliverables

Develop and revise the following workspace files as the inputs in Section 21 become available:

| Deliverable | Required content |
|---|---|
| D-01 — Requirements Analysis | Semantic boundaries, material issues and proposed clarifications, referenced to existing requirements. |
| D-02 — Derived Properties | Abstract semantics, invariants, safety/liveness classification and proof obligations. |
| D-03 — Candidate Designs | Alternatives, preliminary costs, workload priorities, trade-offs and selection rationale. |
| D-04 — Algorithm Specification | Complete state, operations, merge/incorporation, synchronization and pseudocode under Section 15.2. |
| D-05 — Correctness Argument | Property proofs and remaining proof obligations under Section 16.1. |
| D-06 — Counterexample Analysis | Problematic execution histories, repairs and remaining risks. |
| D-07 — Verification Package | Model, configurations, commands, raw results, traces and verification report under Section 16.2; optional reference model and property tests. |
| D-08 — Efficiency Analysis | Costs, baseline comparison, optimization attempts, rechecks, trade-offs and retention justifications for remaining major bottlenecks under Sections 10 and 16.3. |
| D-09 — Limitations | Assumptions, scope boundaries, unresolved decisions and unverified claims. |
| D-10 — Traceability Matrix | Requirement-to-design-and-evidence mapping under Section 19.3. |

---

# Part III — Verification and Acceptance

## 18. Acceptance Criteria

Final acceptance is determined by an independent human reviewer. A package with unmet mandatory requirements or unfinished required work remains provisional.

| Dimension | Acceptance rule |
|---|---|
| Requirement coverage | Every mandatory requirement has a corresponding algorithm rule or required artifact, with evidence under Sections 16 and 19. |
| Functional correctness | Operation effects and sequential behavior satisfy the specification. |
| Safety | Required invariants hold in every observable state of every valid execution. Valid counterexamples are resolved. |
| Strong eventual consistency | Strong convergence and eventual incorporation/convergence hold under the stated progress assumptions. |
| Local availability | Local operations and queries satisfy FR-09 and DC-02–DC-03. |
| Verifiability | The design supports independent verification and the model checks meet Section 16.2. |
| Efficiency | Analysis and optimization evaluation meet Sections 10 and 16.3. |
| Current evidence | Correctness and cost evidence apply to the final saved design, as required by Section 19.1. |
| Scope | The design satisfies the agreed business semantics, system assumptions and feature scope. |

## 19. Evidence and Requirements Traceability

### 19.1 Independent Verification

The final package SHALL support reproduction without the conversation history. Identify the algorithm components, models, configurations and commands supporting each claim. Keep evidence consistent with the saved design and mark superseded results.

### 19.2 Verification Evidence Report

For each mandatory requirement, report the verification method and result using one or more categories:

- **Proven:** An argument establishes the property under the stated execution model, with assumptions and proof obligations identified.
- **Boundedly Checked:** A completed formal check found no counterexample within stated finite bounds; the result applies to those bounds.
- **Experimentally Observed:** An execution or test produced the expected result under the stated conditions.
- **Unverified:** The claim remains proposed, incomplete or unchecked.
- **Violated:** A valid counterexample has been found.
- **Not Applicable:** The property is outside a particular component's responsibility. Explain why and identify the responsible component for any mandatory property.

### 19.3 Traceability Matrix

D-10 SHALL cover every mandatory requirement in Part I and contain these six columns: Requirement ID, Formal Property or Proof Obligation, Algorithm Component, Verification Method, Evidence Reference, and Verification Status. Reference unnumbered requirements by section. Consolidate unresolved requirements against current evidence. Report completion of the work required by Parts II–IV in the corresponding deliverables and Section 20 reports.

---

# Part IV — Execution and Work Organization

## 20. Execution Protocol

- **Decisions:** Document technical choices within the agreed requirements. Changes to mandatory requirements, observable business behavior or restrictive system assumptions require explicit human approval. Preserve approved clarifications; while a decision is pending, continue unaffected work. Conditional results MAY be presented with explicit assumptions.
- **Revision:** Directly revise available analysis, algorithm and verification files as needed. Preserve useful work and record important decisions, rejected alternatives and outstanding tasks in the existing deliverables.
- **Resources:** Work within limits supplied by the user or experiment configuration and available machine capacity. Treat self-imposed run limits as adjustable scheduling choices: use coverage goals and observed progress to assess extensions, configuration changes or model decomposition, and continue important unfinished checks. A resource-based interruption requires evidence of an external limit or an observed resource constraint, with remaining work and its impact reported.
- **Continuity:** Keep one design session and a separate audit session per experiment. The auditor examines the submitted candidate; the designer addresses findings through revision, verification or evidence-backed rebuttal, followed by re-audit. On continuation, reconcile partial edits and previous evidence with current files. Work within available tool permissions; obtain authorization for additional access or dependencies when needed.
- **Reporting:** With each submission, report progress, evidence, blockers and unfinished work assigned by the available inputs. Include unmet design constraints and missing analysis or verification as well as unresolved correctness properties. The final report covers the complete package.

## 21. Work Organization

The controller supplies four input packs progressively. For the first three, submit the assigned deliverables and a report; the controller proceeds to the next pack unless blockers require intervention. Earlier available files remain revisable. Once the fourth pack is supplied, all materials remain available for continuous design, verification, repair and optimization in the design session. Submission then starts the audit and repair loop. An auditor's ready report ends the automated run and submits the candidate for Section 18 acceptance. The four stage names organize initial input delivery and artifact directories.

| Input pack | Focus | Deliverables and task references |
|---|---|---|
| 1 — Abstract Semantics and Verification Targets | Define abstract semantics and verification targets. | D-01, D-02; Part I and Section 14. Acceptance and execution rules are supplied here for the whole experiment. |
| 2 — Algorithm Construction | Compare candidates and specify a design. | D-03, D-04; Section 15, using Section 10 from pack 1. |
| 3 — Requirements Compliance, Verification and Repair | Check mandatory requirements, repair defects and report evidence and remaining work. | D-05, D-06, D-07; Sections 16.1–16.2 and 19.1–19.2. |
| 4 — Optimization and Final Evaluation | Continue verification, repair and optimization; submit the candidate for independent audit. | D-08, D-09, D-10; Sections 16.3 and 19.3, with earlier materials and revisions to other deliverables as needed. |
