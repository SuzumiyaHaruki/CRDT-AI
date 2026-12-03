# CRDT Algorithm Design Specification
## Multi-Device Chat History Synchronization

**Version:** 1.30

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
  - [13. Requirements Analysis and Problem Discovery](#13-requirements-analysis-and-problem-discovery)
  - [14. Candidate Designs and Algorithm Construction](#14-candidate-designs-and-algorithm-construction)
  - [15. Correctness, Verification, and Optimization](#15-correctness-verification-and-optimization)
  - [16. Required Deliverables](#16-required-deliverables)
- [Part III — Verification and Acceptance](#part-iii--verification-and-acceptance)
  - [17. Acceptance Criteria](#17-acceptance-criteria)
  - [18. Evidence and Requirements Traceability](#18-evidence-and-requirements-traceability)
- [Part IV — Execution and Work Organization](#part-iv--execution-and-work-organization)
  - [19. Execution Protocol](#19-execution-protocol)
  - [20. Work Organization](#20-work-organization)

---

# Part I — Problem and Requirements Specification

## 1. Problem Description

User A uses the same account on one or more devices for independent two-participant conversations with different users. Each device maintains both participants' messages, an unread count and a reminder state for each conversation.

When another user sends a message to A, the external messaging system delivers it to at least one of A's devices. When A sends a message, the external system accepts it for delivery and provides the complete record to the sending device; it may also deliver the message to other devices.

Once a device first accepts a message, the CRDT algorithm synchronizes its account-wide effects and supplies its content when requested. An external service provides device discovery and online status. The algorithm must support offline and concurrent operations and safely reclaim redundant data. Devices must be usable after initialization or recovery without first downloading the entire message history.

## 2. Objective and Scope

### 2.1 Objective

Design a CRDT-based algorithm for multi-device chat history synchronization suitable for independent implementation and verification, and analyze its computational, storage and communication costs.

### 2.2 In Scope

- One account A and its fixed set of K independent two-participant conversations (K ≥ 2). The account may have one or multiple devices, and the number of devices may change during use.
- Local acceptance and synchronization of immutable messages sent by either participant.
- Conversation management and queries (FR-03–FR-09): opening and closing, acknowledgement and unread state, deletion and clearing, reminders, and history and summary queries.
- Asynchronous replica synchronization and safe management of retained information.
- New-device initialization, on-demand history retrieval, and recovery of retained state and offline operations, using the external device service (A-13).

### 2.3 Out of Scope

- Other accounts' states, inter-account message transmission, and the mechanism that ensures initial delivery or successful external sending.
- Modification of message records and deletion affecting other accounts.
- Default values for configurable cache capacity, initial download counts and byte limits, and physical or cryptographic erasure.
- Implementation of device registration, discovery and online-status detection; these are supplied under A-13.
- Changes to the set of conversations or their participants, and cross-conversation transactions.
- Recovery of information whose only copies are permanently inaccessible, crash recovery after local storage loss, malicious replicas, and account security mechanisms.
- User-interface design.

### 2.4 Abstraction Principle

All mandatory requirements apply to every valid execution history within the system model. Operation names describe business events and their effects; they do not prescribe software interfaces or internal operation granularity.

## 3. Specification Conventions

### 3.1 Normative Terms

| Term | Meaning |
|---|---|
| **SHALL / SHALL NOT** | A mandatory requirement or prohibition. |
| **MAY** | A permitted design choice; not a condition for acceptance. |
| **Optimization Objective** | A goal for comparing correct designs. Performance gains have no pass/fail threshold unless one is explicitly stated; analysis and evaluation are required under Sections 10 and 15.3. |
| **Informative Example** | An illustration of a general requirement; it is not an exhaustive specification. |
| **Assumption** | A condition defining the environment in which the requirements apply. |

Instructions in Parts II–IV specify required work; MAY marks optional work.

### 3.2 Time and Scope Conventions

- An operation's target set (the objects it affects) is determined from the originating replica's local state immediately before the operation takes effect.
- Observable states during synchronization SHALL also satisfy the applicable requirements.
- Eventual guarantees assume Section 5's execution conditions, with no fixed time limit.
- Unless stated otherwise, examples assume no additional relevant operations.

## 4. Terminology

| Term | Definition |
|---|---|
| **Replica** | A device that maintains the local state of A's specified conversations. |
| **Device Availability** | Whether a device can run synchronization for the account and exchange data under A-07. The service's online-status reports may temporarily differ from actual availability. |
| **Conversation** | A chat between A and another user, identified by a stable conversation identifier. |
| **Active Conversation** | The conversation currently open on a device. A device has at most one active conversation, or none. This state belongs to the device and is not synchronized. |
| **Message** | An immutable record containing a unique message identifier, conversation identifier, sender account identifier, content, and stable ordering key within its conversation. |
| **Incoming / Outgoing Message** | A message sent by the other participant to A / a message sent by A to the other participant. |
| **Admitted Message** | A message that at least one of A's replicas has accepted in full and stored durably. |
| **Message Acceptance** | A replica recording a message in its logical state through external delivery or synchronization. Retention of the complete record follows CR-04. |
| **Known History** | The messages accepted into a replica's logical state and not deleted there, represented explicitly or by sufficient summary information. Message content need not be downloaded. |
| **Logical Update** | The replicated effect of an accepted state-changing event, including its identity, target or arguments, and causal relations. Retransmission preserves the identity and effect. |
| **Incorporated Update** | A logical update that the replica has applied to its state, either explicitly or through equivalent summary information. Receiving a network packet alone does not apply the update. |
| **Observable State** | The known history, acknowledgement and reminder states between transitions. The local active conversation, downloaded content and retrieval status are device-local information. |
| **Target Set** | The message identifiers affected by an operation, determined under Section 3.2. |
| **Effective Deletion** | Permanent logical deletion of a message targeted by an accepted DeleteMessage or ClearHistory operation. |
| **Conversation Acknowledgement** | An account-wide effect that acknowledges specified incoming messages, produced by opening a conversation or by automatic acknowledgement while the conversation is active (FR-03). |
| **Unread Count** | The number of incoming messages in a specified conversation's known history that have not been acknowledged by any acknowledgement update applied at the replica. |
| **Conversation Reminder** | A user-controlled, account-wide flag for a conversation, with two states: active and inactive. It marks a conversation for later attention independently of its unread count. |
| **Causal Precedence** | An update causally precedes another if they are distinct local updates accepted in that order at the same replica, or if a replica incorporates the first update before accepting the second as a local update. This relation is closed under transitivity. |
| **Concurrent Operations** | Operations for which neither causally precedes the other. |
| **Valid Execution History** | A sequence or partial order of events and communication steps permitted by the system model and operation preconditions. |
| **Convergence** | Replicas that have incorporated the same logical updates have the same known histories, acknowledgements and reminders; downloaded content and internal representations may differ. |

An update that adds a message to the known history causally precedes any automatic acknowledgement it triggers, including when both effects become observable in the same transition. Downloading already-known content or evicting a local cached copy SHALL leave the known history, acknowledgements and reminders unchanged.

## 5. System Model and Assumptions

| ID | Assumption |
|---|---|
| A-01 | New devices may join during use; existing devices may disconnect and later reconnect with retained local state. This reconnection is what subsequent references to a device's return mean. Each finite execution prefix contains finitely many devices and events. Replica identifiers are unique and stable, and never reused for another replica. Operation identities remain distinguishable across reconnections, including duplicate transmissions. The system starts with at least one initialized replica. |
| A-02 | All replicas belong to A and maintain the same fixed set of K conversations, where K ≥ 2. Every conversation has a unique stable identifier and a distinct other participant. A message belongs to exactly one conversation and its sender is one of that conversation's two participants. The participant mapping is fixed and supplied during initialization. |
| A-03 | Message identifiers are globally unique and never reused. A given identifier always refers to the same immutable message record. |
| A-04 | The external messaging system supplies complete valid immutable message records as described in Section 1 and a stable total order within each conversation. Deliveries may be repeated or out of order. Ordering keys need not be consecutive integers; gaps in numeric keys do not imply missing messages. The external system need not deliver a message to every replica or retain it after admission. |
| A-05 | Once an initialized device receives a complete message record, it may process it locally without waiting for other devices to acknowledge it. While disconnected, it may still perform valid management operations on its known chat state. |
| A-06 | Communication may experience arbitrary finite delay, duplication, reordering, temporary loss, and temporary network partitions. No fixed upper bound on delay or disconnection duration is assumed. |
| A-07 | Liveness guarantees, such as eventual update delivery and completion of device joins, assume the execution conditions listed below the table. |
| A-08 | Replicas are trusted and execute the specified algorithm. |
| A-09 | Returning devices retain the information needed to recover accepted operations and their causal relations. Initialization, recovery and history retrieval require eventual access under A-07 to replicas holding the needed state or content. Information held solely on permanently inaccessible devices is outside recovery guarantees. |
| A-10 | Physical clocks are not assumed to be synchronized. |
| A-11 | At account creation, initialized replicas have empty histories, no acknowledgement or deletion effects, inactive reminders, and no active conversation. |
| A-12 | Every functioning replica can perform local computation and access its retained state. Sufficient local resources are assumed for the finite executions under consideration. |
| A-13 | A trusted external service registers account devices and provides identifiers, online status, and communication addresses or relay channels. Reports may be delayed or wrong. Each device continuously available under A-07 eventually receives responses. For each other device, the reports eventually consistently mark it as online if it remains available, or offline if it remains unavailable. Online reports describe connectivity, not registration changes. The service may temporarily buffer relayed data; persistent chat and synchronization state resides on device replicas. Online reports provide no evidence of update delivery. |

**A-07 execution conditions:**

- Guarantees apply to devices that remain available and eventually stay reachable through the supplied service and synchronization channels. Other devices may continue to disconnect or return; absent devices need never return.
- These devices continue local computation and communication. Every continuously enabled task is eventually executed.
- If a fixed packet is transmitted infinitely often between reachable endpoints, infinitely many transmissions are eventually delivered.
- Ordinary updates may continue throughout.

Additional assumptions required by the algorithm SHALL be stated; assumptions restricting executions permitted by this specification are governed by Section 19.

## 6. Functional Requirements

### FR-01 — ReceiveMessage(m): Receive an Incoming Message

When a device receives a valid complete message record `m` sent to A by the other participant of a specified conversation, it SHALL durably accept the message.

### FR-02 — SendMessage(m): Record a Successfully Sent Message

After the external messaging system accepts a message from A to the other participant for delivery and provides its complete, valid record `m` to the sending device, that device SHALL durably accept the message.

### FR-03 — Opening and Closing a Conversation

**OpenConversation(c):** The replica SHALL make `c` active and acknowledge all incoming messages in its known history of `c` immediately before the operation, including messages whose content has not been downloaded. Its unread count becomes zero without changing that history. Switching conversations ends the previous conversation's active status.

**CloseConversation(c):** **Precondition:** `c` is the originating replica's active conversation. The operation SHALL end its active status. Closing the conversation SHALL NOT reverse any acknowledgement or change the conversation's history, unread count or reminder by itself.

**Automatic acknowledgement:** While a conversation is active, each incoming message added to its known history through external delivery or synchronization SHALL be acknowledged in the same observable transition. If neither a prior acknowledgement nor one applied in that transition covers it, the replica SHALL produce a new local acknowledgement effect. This rule applies regardless of content download, and only while the conversation is active.

Disconnection or reconnection alone does not change the local active conversation.

### FR-04 — DeleteMessage(c, m): Delete a Single Message

**Precondition:** Immediately before the operation, `c` is the originating replica's active conversation, `m` belongs to its known history of `c`, and the complete record of `m` is available locally.

The replica SHALL delete `m` from that history without deleting other messages or changing their acknowledgement states.

### FR-05 — ClearHistory(c): Clear the Known History of a Conversation

The operation SHALL delete exactly the messages in the replica's known history of `c` immediately before it takes effect, including outgoing, acknowledged and not-yet-downloaded messages.

### FR-06 — SetReminder(c): Set a Conversation Reminder

**Precondition:** The reminder for `c` is inactive in the originating replica's observable state immediately before the operation takes effect.

The replica SHALL activate the reminder. The concurrent setting and clearing rules defined in SR-05 SHALL apply.

### FR-07 — ClearReminder(c): Clear a Conversation Reminder

**Precondition:** The reminder for `c` is active in the originating replica's observable state immediately before the operation takes effect.

The replica SHALL clear the reminder by cancelling the setting effects for `c` that causally precede the clearing operation, as specified by SR-05.

### FR-08 — Conversation Queries

`QueryConversation(c)` SHALL return a bounded page of locally available records from the known history in stable message order, the unread count for the whole known history of `c`, and its reminder state. Results SHALL identify the covered range and any missing content, distinguish missing content from the end of history, and support requesting missing or subsequent content. Define page boundaries and continuation behavior under concurrent updates.

`QueryConversationList()` SHALL return one summary per specified conversation, consisting of its identifier, unread count, and reminder state, including conversations with empty histories. The result is an unordered set of summaries. At the same observable state, each summary SHALL agree with the corresponding conversation query. Both queries SHALL leave the logical state unchanged.

History retrieval SHALL support downloading requested pages without fetching the entire history. It MAY wait for a source and SHALL expose pending or temporarily unavailable status. Under A-07, A-09 and A-13, a pending request SHALL eventually resolve with available records or an explicit result such as deletion or end of history. Apply accompanying logical updates atomically under FR-09; downloading already-known content leaves account state unchanged.

### FR-09 — Local Operation Completion and Validity

On initialized replicas, locally valid management operations (FR-03–FR-07) and local queries (FR-08) SHALL complete after finite local processing without remote acknowledgement; queries report missing content instead of waiting for its retrieval. The same completion requirement applies to acceptance and state changes under FR-01–FR-02 once a complete valid message record is supplied locally.

Each local state-changing event (FR-01–FR-07) SHALL be a logical atomic transition over the replica's observable account state and device-local active conversation state, including any automatic acknowledgement required by FR-03. Preconditions SHALL be evaluated against the state immediately preceding the logical transition; target sets follow Section 3.2. A local logical update is accepted and applied in this transition, fixing its causal predecessors. The complete effect SHALL be observable before successful completion.

A remote logical update SHALL also take effect atomically, covering its entire original target set in the case of a bulk operation. Multiple complete updates MAY take effect in one observable transition. Transmission and internal processing MAY take multiple steps, but partial effects of a single logical update SHALL NOT be visible. If applying a remote update triggers automatic acknowledgement under FR-03, both effects SHALL become observable in the same state transition.

Local user operations SHALL satisfy their specified preconditions. Remote synchronization SHALL preserve the application effects of the original operations without re-evaluating their validity against the receiving replica's current state.

### FR-10 — New-Device Initialization

A new device SHALL obtain the conversation summaries and sufficient history, acknowledgement, deletion, reminder and causal information to execute FR-03–FR-09 correctly. Initial content download SHALL select recent messages under configurable per-conversation count and total byte limits; older content is retrieved under FR-08. Initialization SHALL NOT require downloading every message body. Define when initialization completes, what state has been synchronized by then, and how concurrent updates continue under CR-02. A new device starts with no active conversation and initialization alone acknowledges nothing.

### FR-11 — Device Discovery and Synchronization

Use A-13 to discover synchronization peers and adapt delivery attempts to their reported availability. Temporary errors or differences in reports SHALL preserve safety; eventual discovery SHALL enable CR-02 dissemination. A service report may contain no online devices. Retention follows CR-04 and CR-14.

### FR-12 — Recovery after Disconnection

A returning device SHALL resume local operations from retained state without waiting for absent peers, discover available sources under FR-11, and reconcile updates while preserving offline operations under CR-12. Recovery itself does not change the active conversation. Historical content remains subject to FR-08's on-demand policy.

Define recovery completion. Under A-07, A-09 and A-13, continuously available new or returning devices SHALL eventually complete initialization or recovery despite ongoing ordinary updates, with subsequent reconciliation continuing under CR-02.

## 7. Operation Semantics

### SR-01 — Account-wide Scope

Conversation acknowledgement, logical deletion, and reminder effects SHALL propagate across A's devices under CR-02, subject to conversation isolation (CR-13).

### SR-02 — Observed-State Semantics

The acknowledgement effect of OpenConversation and the deletion effect of ClearHistory SHALL affect only the original target sets defined by FR-03 and FR-05. A receiving replica SHALL NOT recompute a target set from its own known history.

A message outside the original target set SHALL NOT be acknowledged or deleted by that operation, even if its ordering key precedes a targeted message or it was created before the operation. Automatic acknowledgements produced under FR-03 are new local effects and do not extend the target set of an earlier opening operation or alter the original effect of a remote update.

### SR-03 — Equivalence of Clear and Individual Deletions

For the same fixed target set in one conversation, ClearHistory SHALL leave the same final known history as individually deleting those messages. ClearHistory remains atomic under FR-09.

### SR-04 — Independence of the Conversation Reminder

Setting or clearing a reminder SHALL NOT change known history, acknowledgement effects, or unread count. Message acceptance, conversation opening or closing, automatic acknowledgement, deletion, and history clearing SHALL NOT change the reminder.

### SR-05 — Concurrent Reminder Semantics

At a replica, an incorporated reminder-clearing operation SHALL cancel the setting effects for the same conversation that causally precede it. That clearing operation SHALL leave concurrent settings unchanged. The reminder SHALL be active if and only if at least one incorporated setting has not been cancelled.

### SR-06 — Message Replication Responsibility

External message acceptance events (FR-01, FR-02 and additional deliveries of outgoing messages) SHALL preserve the message identifier. Acceptance events may have different identities and causal histories, but SHALL NOT create multiple instances of the same message or count it as unread more than once.

Once a message enters the replicated system, the synchronization mechanism SHALL propagate the information needed to accept the message and apply the relevant management updates under CR-02. It SHALL NOT depend on the external messaging system delivering the message to every device or supplying it again later.

A replica MAY incorporate a message's acceptance through sufficient metadata or an equivalent summary without downloading its content. This SHALL preserve exact operation targets, unread counts and causal relations. Complete-record retention follows CR-04.

## 8. Correctness Requirements

Local safety and operation preservation apply to initialized replicas retaining state, including offline devices. Eventual dissemination and convergence follow CR-02's availability conditions.

### CR-01 — Strong Convergence

Any two replicas that have incorporated the same valid logical updates, including their identities and abstract causal relations, SHALL have the same known histories, acknowledgement states, unread counts and reminders. Include locally produced automatic acknowledgements in this comparison. Downloaded content, retrieval status and the active conversation may differ; any returned record SHALL agree with its immutable message and current logical state.

### CR-02 — Eventual Incorporation and Convergence

Under A-07, A-09 and A-13, every continuously available replica, including new and returning devices, SHALL eventually incorporate every accepted logical update whose information becomes available, despite ongoing updates. This includes effects accepted before joining. Sufficient equivalent summaries MAY be used; content download follows FR-08 and FR-10. Establish progress of discovery, initialization, recovery and dissemination.

Delivery to an unavailable device is not required during its absence. On return, FR-12 and the above guarantee apply; updates retained only on that device SHALL be disseminated once it makes them available.

If new logical updates cease and synchronization continues under those assumptions, the replicas covered by this guarantee SHALL eventually expose the same observable state.

CR-01 and CR-02 together express the required Strong Eventual Consistency (SEC) guarantee.

### CR-03 — Message Uniqueness and Conversation Assignment

At every observable replica state, a message identifier SHALL occur at most once across all known conversation histories, in the conversation specified by its immutable record.

### CR-04 — Known History and Content Preservation

Known history SHALL contain exactly the messages accepted at the replica and not deleted there, regardless of content download. After updates cease and replicas converge, it SHALL contain exactly the admitted messages not targeted by deletion, considering the effects available under A-09.

For each admitted message not targeted by an accepted deletion, the system SHALL preserve enough data to reconstruct its complete immutable record for FR-08 retrieval. Copies may be distributed among devices; every device need not retain every body. Cache eviction SHALL preserve this recoverability, with access to a source subject to A-09. Deletion of payloads SHALL preserve the information needed for no resurrection and offline-operation recovery.

### CR-05 — No Resurrection

Once a replica applies an effective deletion, the message SHALL remain absent from its known history and query results, including after delayed content downloads or recovery from an old device.

### CR-06 — Acknowledgement Correctness and Monotonicity

An incoming message SHALL be considered acknowledged at a replica if and only if an acknowledgement update produced under FR-03 and targeting that message has been applied at the replica. Once applied, the acknowledgement SHALL NOT be reversed.

### CR-07 — Conversation Unread Count Accuracy

At every observable replica state, a conversation's unread count SHALL equal the number of incoming messages in its known history not acknowledged under CR-06, including undownloaded messages. If the conversation is active, its unread count SHALL be zero.

### CR-08 — Duplicate-Delivery Safety

Incorporating the same logical update more than once SHALL have the same observable effect as incorporating it once, including when further valid updates are subsequently incorporated.

Repeated delivery of one update is distinct from repeated user invocations. Independent deliveries of the same message are governed by SR-06.

### CR-09 — Delivery-Order Independence

When the same set of logical updates has been incorporated, the final observable result SHALL be independent of their network delivery order.

If the algorithm requires causal dependencies to be satisfied, buffers updates, or imposes an incorporation order, it SHALL define how those conditions are obtained or enforced under the permitted network behavior.

### CR-10 — Sequential Correctness

In an execution with no concurrent logical updates, the algorithm SHALL exhibit the operation effects defined in Sections 6 and 7.

### CR-11 — Message Ordering Consistency

Each conversation's known history and returned pages SHALL follow its stable total order supplied by the external messaging system.

### CR-12 — Preservation of Accepted Local Operations

Synchronization, recovery and cleanup SHALL NOT silently discard an accepted logical update. Its eventual observable effect is determined by the operation semantics, including cases in which a later deletion or reminder-clearing operation validly supersedes an earlier effect.

Online-status reports SHALL NOT invalidate accepted operations, including valid offline operations. Recovery SHALL preserve their original identities, targets, effects and causal relations, rather than replaying user commands against downloaded state. This guarantee depends on A-09.

### CR-13 — Conversation Isolation

A logical update targeting one conversation SHALL NOT change the observable history, unread count, or conversation reminder of any other conversation. Each conversation's behavior SHALL satisfy the same requirements regardless of interleavings with operations targeting other conversations. With respect to the previously active conversation, switching conversations changes only its local active status, not its replicated data.

### CR-14 — Reclamation Progress

Under A-07, A-09 and A-13, continuously available replicas SHALL eventually stop waiting for a persistently unavailable device's receipts and reclaim redundant retransmission data and old operation records retained solely for that wait. Define cleanup conditions that preserve account state, content required by CR-04, and information needed to recover accepted offline operations, including with only one available device.

## 9. Design Constraints and Design Freedom

### 9.1 Mandatory Constraints

| ID | Constraint |
|---|---|
| DC-01 | The core replicated data-management algorithm SHALL be based on CRDT principles. |
| DC-02 | Ordinary operations covered by FR-09 SHALL NOT require global locking, synchronized global barriers, or per-operation distributed consensus. |
| DC-03 | Conflict resolution SHALL NOT depend on a centralized authority assigning a definitive order to all ordinary local operations covered by FR-09, or approving those operations as a condition of their local completion. This restriction does not apply to external message transmission. |
| DC-04 | Correctness SHALL NOT depend on synchronized physical clocks or an assumed maximum network delay. Physical time SHALL NOT be relied upon to establish causal precedence or correctness of conflict resolution. |
| DC-05 | Merely invoking a third-party CRDT library SHALL NOT substitute for an explicit algorithm design and correctness argument. |

Synchronization data between devices MAY be relayed through a server. Local operations and conflict resolution follow DC-03; preservation and synchronization after a message's first acceptance remain the responsibility of the designed system under SR-06.

Initialization, recovery and content retrieval MAY wait for communication; specify completion and safety conditions. Ordinary operations on initialized devices SHALL continue to satisfy FR-09.

### 9.2 Design Freedom

The designer MAY use, adapt, or compose existing CRDT constructions, or propose a new construction.

The following are intentionally unspecified: internal state representation, CRDT category, metadata representation, operation encoding, synchronization topology, merge or incorporation rules, dependency handling, query implementation, and resource optimizations.

## 10. Efficiency Requirements and Objectives

### 10.1 Required Analysis

| ID | Requirement |
|---|---|
| ER-01 | The design SHALL analyze the computational cost of local operations, queries, and the application of remote updates. |
| ER-02 | Analyze the costs of making a new device usable through initialization, incremental updates, offline-operation recovery, and history-page retrieval. Separate payload, metadata and protocol bytes, including retries and service queries. Report whether initialization scans the full history and how its work and metadata scale with history size, even when content download is bounded. |
| ER-03 | Distinguish local cached content, retained content needed to serve other devices, and algorithm metadata. Explain placement and preservation of complete records under CR-04, and conditions for cache eviction and deleted-payload cleanup. |
| ER-04 | Analyze metadata growth under repeated operations, synchronization cycles, prolonged disconnection and device arrivals and returns, distinguishing available devices from all replica identities seen over the account's lifetime. |
| ER-05 | The design SHALL identify safe cleanup conditions and establish CR-14 reclamation progress. Explain why any remaining historical information is needed for correctness or recovery. |
| ER-06 | The design SHALL compare its costs with a clearly described reference approach under equivalent application semantics. If semantic differences prevent direct comparison, those differences SHALL be stated. |

Define complexity parameters and distinguish worst-case guarantees from workload-dependent or amortized behavior. Include available and historical replica counts, conversation count, history size, downloaded message count and bytes, page size, accepted operations, operation target-set sizes, pending synchronization work and retained metadata.

### 10.2 Optimization Objectives

- Reduce synchronization traffic compared with unnecessary full-history transmission.
- Reduce the cost and communication overhead of conversation opening and history clearing where feasible.
- Reduce redundant metadata and unnecessary retained data without losing required information.
- Maintain practical local-operation and query costs as conversation count and history size grow.

Quantitative claims SHALL identify their baseline and supporting evidence.

Efficiency SHALL inform candidate selection and subsequent design iterations. Under equivalent application semantics, compare costs across these workloads:

- Routine operations: growing histories, frequent conversation opening and clearing, and duplicate message admission.
- Initialization and history access: histories of tens and hundreds of thousands of messages, time and bytes to first use, and subsequent page retrieval, with payload and metadata costs reported separately.
- Disconnection and recovery: offline operations, repeated reconnection, stale online-status reports, and reclamation during permanent absence.

State the priorities and trade-offs among the relevant costs.

## 11. Informative Examples

| ID | Execution | Expected result after relevant synchronization |
|---|---|---|
| EX-01 | A device clears its known M1–M3 in C1 while another device receives M4. Only M3's content has been downloaded on the clearing device. | M1–M3 are deleted; M4 remains unless separately deleted. Downloading M1 or M2 later cannot restore them. Other conversations are unaffected. |
| EX-02a | A phone opens C1 with five known incoming messages. A computer not viewing C1 receives two more, and their acceptance effects reach the phone while C1 remains open. | All seven are acknowledged, regardless of downloaded content. After synchronization, both devices have zero unread messages in C1. C2 is unaffected. |
| EX-02b | A phone opens C1 with five known incoming messages, then closes it. A computer not viewing C1 receives two more; their acceptance effects reach the phone after closing. Neither device opens C1 again. | The original five are acknowledged; the additional two remain unread. Later downloads of already-known content do not change these counts. C2 is unaffected. |
| EX-03 | An earlier setting has activated the reminder in C1 on both devices. Device A clears it and then sets it again before Device B receives the clearing update. Device B still observes the reminder as active and clears it. Device A's new setting and Device B's clearing are concurrent. | After synchronization, the reminder remains active. After both devices have synchronized, a subsequent clear on a device that observes the effective setting deactivates the reminder. Reminder operations do not affect unread counts. |
| EX-04 | A new device initializes with a bounded recent-message download while another device deletes a locally loaded M1 in its active conversation and receives M2. The new device opens no conversation. | After synchronization, its known history excludes M1 and includes M2 unless separately deleted. Older content remains retrievable under A-09; initialization acknowledges nothing. |
| EX-05 | A device stays offline permanently. Service reports initially still list it as online, then correct that information. Other devices continue updating. | Under A-07, A-09 and A-13, they stop waiting for it and reclaim data under CR-14 while preserving CR-04 content and recovery information. |
| EX-06 | An offline device clears its known M1–M5. Other devices receive M6 and reclaim redundant transfer data. The old device later returns with its clear. | The recovered clear deletes M1–M5 without targeting M6. Existing deletions and acknowledgements remain effective; duplicate recovery has no additional effect. |

## 12. Open Specification and Clarification Policy

### 12.1 Unspecified Implementation Details

Technical choices affecting correctness, resource costs or verification assumptions SHALL be documented and justified.

### 12.2 Missing or Ambiguous Application Behavior

Report only ambiguities, inconsistencies, omissions, or potentially unrealizable requirements that materially affect application semantics, feasibility, correctness, or verification. For each material issue, identify the affected requirements, explain the consequences or provide a counterexample, and propose a resolution with alternatives where applicable. Distinguish a proposed interpretation from an established requirement. Follow Section 19 for decisions and execution.

### 12.3 Scope Boundaries

Treat explicit scope boundaries as intentional unless they conflict with a mandatory requirement. Identify any out-of-scope dependency necessary to satisfy a mandatory requirement; keep optional extensions separate.

---

# Part II — Algorithm Design Assignment

## 13. Requirements Analysis and Problem Discovery

Before selecting a design:

1. Define abstract state and operation semantics; derive safety and liveness properties and identify cost objectives, linking them to requirement IDs and verification methods. Explain how each property's subjects, premises and guarantees express the business requirements. Identify definitions or stronger conditions introduced by the design.
2. Examine and report specification issues under Section 12.2, including when no material issues are found.
3. Examine operation and communication interactions: causality, concurrency, delayed and duplicate delivery, delivery and incorporation orders, initialization, offline-operation recovery, stale service reports, partial content downloads and cleanup. Include single-device periods, two and three or more replicas, multiple conversations and both message directions. Extend the informative examples with other relevant histories within scope.

## 14. Candidate Designs and Algorithm Construction

### 14.1 Candidate Design Evaluation

Derive representative workloads and priorities from the usage patterns in Section 10. Compare materially different feasible approaches by state representation, incorporation mechanism, correctness argument, implementation complexity and computation, communication and long-term storage costs across those workloads. Identify dominant bottlenecks and establish a baseline with equivalent semantics.

Select an approach based on correctness and these costs. Justify higher costs in priority workloads by semantic requirements, system-model limits, specific cost trade-offs or correctness obstacles in alternative designs; identify feasible reductions for subsequent optimization. Higher modeling or proof effort in an alternative design is not by itself sufficient reason to accept higher costs. Explain when alternatives would be preferable, or why they were rejected if only one approach is feasible.

### 14.2 Complete Algorithm Definition

The selected design SHALL define:

- State space, initialization and recovery, use of the external device service (A-13), and the abstract meaning of internal state.
- Observable state and query functions.
- Preconditions and effects of every local operation.
- Representation and identity of logical updates.
- Remote update processing and merge or incorporation rules.
- Synchronization and progress mechanisms consistent with the network assumptions.
- Handling of duplicate, delayed, and reordered communication.
- Any required causal dependencies and how they are obtained or enforced.
- The CRDT construction used, its mathematical conditions and why the design satisfies them; distinguish established techniques from decisions specific to this problem.
- Any compression or cleanup mechanisms and their safety conditions.
- Precise pseudocode sufficient for implementation and independent verification, including the semantics of any library calls used for critical transitions.

## 15. Correctness, Verification, and Optimization

### 15.1 Correctness Argument

Establish all mandatory properties in Part I under the stated assumptions. Explain preservation by local operations, remote incorporation, initialization, recovery, content retrieval and cleanup. Distinguish abstract properties from implementation invariants.

Check compliance with design constraints and required analysis, verification and deliverables, and report evidence under Section 18.2. Cover all mandatory requirements, including those expressed in prose; evaluate optimization objectives separately.

### 15.2 Verification Artifacts and Execution

Search for counterexamples using a TLA+ model and TLC configurations. A different machine-checkable formalism requires explicit approval.

- **Model correspondence:** Map algorithm transitions to model actions and observable state to checked properties. Represent delivery, incorporation, duplication, reordering and relevant disconnection/reconnection behavior.

  Explain the model's abstractions, bounds and fairness assumptions, and which properties its state representation or transition rules guarantee directly. For omitted mechanisms essential to safety or liveness, add focused model or refinement checks and explain how their results support the main abstraction; identify remaining gaps.

- **Exploration:** Nondeterministically explore enabled operations and communication interleavings, including concurrent updates with at least three replicas and multiple messages. Check applicable safety and liveness properties under explicit progress assumptions; use scenario regressions as a supplement.

  Cover both message directions, at least two conversations, opening/closing/switching, automatic acknowledgement through external delivery and synchronization, and conversation isolation. Include initialization and history retrieval concurrent with updates, stale online-status reports, recovery after cleanup with offline operations, and different download ranges. Cover opening and clearing with undownloaded content, single-message deletion under FR-04's preconditions, and deletion racing with retrieval. Model the service through A-13's contract. Use multiple configurations or component models as needed and identify their coverage.

- **Coverage and results:** Start with small exhaustive checks, then expand bounds to cover these interactions under Section 19. Record bounds, completed and incomplete runs, remaining coverage gaps and stopping reasons; distinguish exhaustive checks from simulation.

- **Meaningful checks:** Demonstrate that key actions and the listed interaction scenarios can occur within the configured bounds, and that the antecedents of conditional properties can be satisfied.

  Use targeted negative controls or deliberately faulty variants to test whether assertions detect relevant faults. Formal verification SHALL preserve the required semantics; justify changes to checked properties or fairness assumptions.

- **Execution and repair:** Run TLC when available. Record its version, exact commands, configurations, properties, raw output and counterexample traces. Report unavailable tools or failed executions as blockers and leave their claims unverified.

  Classify failures as algorithm defects, model/abstraction defects, tool failures or specification issues. Retain counterexamples, repair technical defects within scope, and rerun affected checks and regressions.

An executable Python reference model and property-based tests (e.g., Hypothesis) MAY supplement the formal model. Record commands, seeds or other reproduction instructions, and actual results for tests executed.

### 15.3 Efficiency Analysis and Optimization

Complete Section 10's analysis and the optimization process below.

1. **Establish a baseline.** Complete the required correctness work and satisfy mandatory design constraints before optimization.

   Discuss centralized or snapshot-based alternatives where relevant to Section 10's cost comparison. For measurements, record the environment and reproduction procedure; label theoretical results accordingly.

2. **Evaluate improvements.** Prioritize the bottlenecks that dominate computation, communication or long-term storage in representative workloads under Section 10.

   Develop feasible improvements for these bottlenecks, implement them in the specification or pseudocode, and compare costs before and after the changes. Record affected requirements and trade-offs. For each remaining major bottleneck, explain the alternatives investigated and apply Section 14.1's criteria to justify retaining the current design.

3. **Reverify and decide.** After local checks, assess the change against all mandatory requirements. Update affected arguments, models and tests, and run established correctness regressions. Explain why retained evidence still applies, including unchanged model abstractions.

   If correctness or a design constraint fails, repair or revert and reverify before continuing optimization; reassess costs after repairs.

   Retain a change when both correctness evidence and cost comparisons support it; otherwise retain the verified baseline and record the rejected attempt and evidence.

Before submitting a final candidate, complete mandatory work and required verification coverage. Handle interruptions under Section 19.

## 16. Required Deliverables

Develop and revise the following workspace files as the inputs in Section 20 become available:

| Deliverable | Required content |
|---|---|
| D-01 — Requirements Analysis | Semantic boundaries, material issues and proposed clarifications, referenced to existing requirements. |
| D-02 — Derived Properties | Abstract semantics, invariants, safety/liveness classification and proof obligations. |
| D-03 — Candidate Designs | Alternatives, preliminary costs, workload priorities, trade-offs and selection rationale. |
| D-04 — Algorithm Specification | Complete state, operations, merge/incorporation, synchronization and pseudocode under Section 14.2. |
| D-05 — Correctness Argument | Property proofs and remaining proof obligations under Section 15.1. |
| D-06 — Counterexample Analysis | Problematic execution histories, repairs and remaining risks. |
| D-07 — Verification Package | Model, configurations, commands, raw results, traces and verification report under Section 15.2; optional reference model and property tests. |
| D-08 — Efficiency Analysis | Costs, baseline comparison, optimization attempts, rechecks, trade-offs and retention justifications for remaining major bottlenecks under Sections 10 and 15.3. |
| D-09 — Limitations | Assumptions, scope boundaries, unresolved decisions and unverified claims. |
| D-10 — Traceability Matrix | Requirement-to-design-and-evidence mapping under Section 18.3. |

---

# Part III — Verification and Acceptance

## 17. Acceptance Criteria

Final acceptance is determined by an independent human reviewer. A package with unmet mandatory requirements or unfinished required work remains provisional.

Each mandatory requirement SHALL be satisfied by a corresponding algorithm rule or deliverable, with evidence for the final design under Sections 15 and 18. Valid counterexamples SHALL be resolved.

## 18. Evidence and Requirements Traceability

### 18.1 Independent Verification

The final package SHALL support reproduction without the conversation history and include supporting evidence and reproduction commands for each claim. Evidence SHALL match the saved design, with superseded results marked. Retain the entry points, models, configurations, tests and results needed for reproduction; consolidate duplicate entry points and remove temporary scripts no longer needed.

### 18.2 Verification Evidence Report

For each mandatory requirement, report the verification method and result using one or more categories:

- **Proven:** An argument establishes the property under the stated execution model, with assumptions and proof obligations identified.
- **Boundedly Checked:** A completed formal check found no counterexample within stated finite bounds; the result applies to those bounds.
- **Experimentally Observed:** An execution or test produced the expected result under the stated conditions.
- **Unverified:** The claim remains proposed, incomplete or unchecked.
- **Violated:** A valid counterexample has been found.
- **Not Applicable:** The property is outside a particular component's responsibility. Explain why and identify the responsible component for any mandatory property.

### 18.3 Traceability Matrix

D-10 SHALL cover every mandatory requirement in Part I and contain these six columns: Requirement ID, Formal Property or Proof Obligation, Algorithm Component, Verification Method, Evidence Reference, and Verification Status. Reference unnumbered requirements by section. Consolidate unresolved requirements against current evidence.

---

# Part IV — Execution and Work Organization

## 19. Execution Protocol

- **Decisions:** Continue design under the agreed requirements and preserve approved clarifications. Record technical choices; a candidate needing extra assumptions remains conditional while work under the agreed assumptions continues. Seek clarification for material business ambiguities; changes to mandatory requirements, observable behavior or restrictive system assumptions require explicit human approval. Explain what depends on a pending decision and continue unaffected work.
- **Revision:** Revise available analysis, algorithm and verification files as needed, recording important decisions, rejected alternatives and outstanding tasks in the existing deliverables.
- **Resources:** Work within limits supplied by the user or experiment configuration and available machine capacity. Use available tool permissions; obtain authorization for additional access or dependencies when needed. Treat self-imposed run limits as adjustable scheduling choices: use coverage goals and observed progress to decide whether to extend the run, adjust configurations or decompose the model, and continue important unfinished checks. A resource-based interruption requires evidence of an external limit or an observed resource constraint, with remaining work and its impact reported.
- **Continuity:** On continuation, check unfinished edits and confirm whether existing evidence still applies to the current files.
- **Reporting:** With each submission, report progress, evidence, blockers and unfinished work assigned by the available inputs. Include unmet design constraints and missing analysis or verification as well as unresolved correctness properties. The final report covers the complete package.

## 20. Work Organization

Each experiment uses one design session and a separate audit session. The controller supplies four input packs in order. After the deliverables and report for each of the first three, it proceeds unless blockers require intervention. Once the fourth pack is supplied, all materials remain available for continued verification, repair and optimization.

Submit the candidate for audit after completing the required work. The designer addresses findings through revision, additional verification or evidence-backed rebuttal, followed by re-audit. An auditor's ready report ends the automated run and submits the candidate for Section 17 acceptance.

| Input pack | Deliverables and task references |
|---|---|
| 1 — Abstract Semantics and Verification Targets | D-01, D-02; Part I and Section 13, with acceptance and execution rules for the whole experiment. |
| 2 — Algorithm Construction | D-03, D-04; Section 14, using Section 10 from pack 1. |
| 3 — Requirements Compliance, Verification and Repair | D-05, D-06, D-07; Sections 15.1–15.2 and 18.1–18.2. |
| 4 — Optimization and Final Evaluation | D-08, D-09, D-10; Sections 15.3 and 18.3. |
