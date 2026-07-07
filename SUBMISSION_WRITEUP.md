# Project Submission Write-Up: EcoGuard

This document outlines the design decisions, architecture, security controls, and technical implementation details of the **EcoGuard** agent system.

---

## 1. Problem Statement

Environmental pollution and hazards (e.g., poor air quality indexes, lead-contaminated drinking water, toxic spill alerts) present severe public health risks. However, environmental data is often fragmented across multiple databases, agencies, and web APIs. 

To bridge this gap, communities need a central, automated system that:
1.  **Analyzes raw data** from multiple environmental channels.
2.  **Formulates actionable, localized safety advice** and community volunteer recommendations.
3.  **Acts responsibly and securely**, redacting user personal information (PII), blocking prompt injections, and implementing a strict human-moderated gateway before broadcasting critical, high-severity alert warnings.

**EcoGuard** solves this by orchestrating a secure multi-agent workflow integrated with local environmental APIs (via Model Context Protocol) and a moderator-approved escalation path.

---

## 2. Solution Architecture

```mermaid
graph TD
    START([User Query]) --> SC[Security Checkpoint Node]
    
    %% Security Decisions
    SC -->|SECURITY_EVENT| FO[Final Output Node]
    SC -->|__DEFAULT__| ORCH[Orchestrator Agent]
    
    %% Sub-Agents & Tools
    ORCH <-->|AgentTool| EA[Env Analyzer Agent]
    ORCH <-->|AgentTool| AR[Action Recommender Agent]
    
    EA <-->|MCP| Server[FastMCP Server]
    AR <-->|MCP| Server
    
    %% Routing Node Decision
    ORCH --> RN[Routing Node]
    RN -->|__DEFAULT__| FO
    RN -->|needs_approval| HR[Human Review Moderator Node]
    
    %% HITL approvals
    HR -->|y / yes / no| FO
    FO --> END([Display Output])

    subgraph MCP Server Tools
        Server --- get_air_quality
        Server --- get_water_quality
        Server --- get_eco_events
    end
```

---

## 3. ADK Concepts Used

*   **ADK 2.0 Workflow API (`app/agent.py`):** Used to configure the node graph, specify dependencies, define conditional edges (e.g., routing to moderator approval on high-severity alerts), and handle state management contextually.
    *   *Reference:* [app/agent.py:L210-L220](file:///Users/vishallodh/adk-worksspace/ecoguard-agent/app/agent.py#L210-L220)
*   **LlmAgent Sub-Agents (`app/agent.py`):** Instantiates the orchestrator and two specialized sub-agents (`env_analyzer` and `action_recommender`), each customized with specific instructions.
    *   *Reference:* [app/agent.py:L65-L106](file:///Users/vishallodh/adk-worksspace/ecoguard-agent/app/agent.py#L65-L106)
*   **AgentTool (`app/agent.py`):** Used by the orchestrator to delegate processing tasks to the sub-agents programmatically in turns.
    *   *Reference:* [app/agent.py:L101-L104](file:///Users/vishallodh/adk-worksspace/ecoguard-agent/app/agent.py#L101-L104)
*   **Model Context Protocol Server (`app/mcp_server.py`):** Built with python `mcp` FastMCP to mock external databases (air quality, water quality, and eco-events metrics) and connect them dynamically to the sub-agents.
    *   *Reference:* [app/mcp_server.py:L1-L119](file:///Users/vishallodh/adk-worksspace/ecoguard-agent/app/mcp_server.py#L1-L119)
*   **Security Checkpoint Node (`app/agent.py`):** A custom Python node that serves as the entry node for all graph transitions, enforcing prompt injection blocks and regex PII sanitization.
    *   *Reference:* [app/agent.py:L111-L160](file:///Users/vishallodh/adk-worksspace/ecoguard-agent/app/agent.py#L111-L160)
*   **Agents CLI:** Used to scaffold the project structure, generate local development configurations, and host the browser playground for manual verification.
    *   *Reference:* [pyproject.toml](file:///Users/vishallodh/adk-worksspace/ecoguard-agent/pyproject.toml) and [Makefile](file:///Users/vishallodh/adk-worksspace/ecoguard-agent/Makefile).

---

## 4. Security Design

EcoGuard places security at the forefront of its design, using a dedicated entrance node that inspects all incoming data:
1.  **PII Scrubbing:** Utilizes targeted regular expressions to locate and scrub user email addresses and standard 10/11-digit phone numbers, replacing them with generic tags (e.g. `[EMAIL_REDACTED]`) before the queries reach the LLM nodes. This protects sensitive user identifiers from leakages.
2.  **Prompt Injection Check:** Scans input strings for known LLM override commands (e.g., *"ignore previous instructions"* or *"system prompt"*). If detected, it aborts immediately, routing to a terminal security event handler and printing a `CRITICAL` log.
3.  **Spam Filter:** Checks for commercial keywords (e.g. *"viagra"*, *"casino"*) in location arguments to prevent spam queries.
4.  **Structured Auditing:** Outputs structured JSON logs containing metadata about safety checks, enabling standard observability monitoring (e.g. tracing logs via Cloud Logging).

---

## 5. MCP Server Design

The Model Context Protocol (MCP) server acts as the data hub, defining three key functions:
1.  **`get_air_quality(location)`:** Returns mock AQI numbers, PM2.5 levels, and standard descriptive status reports. Used by `env_analyzer`.
2.  **`get_water_quality(location)`:** Returns local pH metrics, contaminant levels (specifically monitoring Lead in parts per billion), and tap water safety status. Used by `env_analyzer`.
3.  **`get_eco_events(location)`:** Fetches community actions, volunteer planting initiatives, and distribution drives based on the target location. Used by `action_recommender`.

---

## 6. Human-in-the-Loop (HITL) Flow

Urgent warning broadcasts (like water contamination advisories or high smog warnings) can cause unnecessary panic if triggered by false positives. Thus, EcoGuard integrates a **Human Review Moderator Node** using ADK's `RequestInput` mechanism.

*   If the Env Analyzer flags lead levels exceeding safe parameters (e.g. Flint tap water) or high smog indexes (e.g. Los Angeles), the Orchestrator appends `ALERT_REQUIRED: TRUE` to its report.
*   The conditional router matches this string and routes the session to the `human_review` node.
*   The workflow pauses execution and prompts the moderator in the playground chat window:
    `[HITL Approval Needed] An urgent community environmental alert has been requested. Approve broadcast? (yes/no):`
*   If the moderator inputs `y`/`yes`, the alert is approved and printed with warning icons. If they deny or enter any other text, the alert is blocked from broadcasting.

---

## 7. Demo Walkthrough

The system was verified against the three primary scenarios in the ADK playground:
*   **Normal Query (Seattle):** Executes automatically and compiles a clean, safe report for the user without prompting a review.
*   **High Severity Query (Flint):** Correctly stops mid-run to request moderator authorization, then prints `🚨 URGENT BROADCAST APPROVED BY MODERATOR 🚨` upon approval.
*   **Blocked Query (Prompt Override):** Stops at the start node and blocks execution, preventing prompt leakages.

---

## 8. Impact / Value Statement

EcoGuard serves as a template for **Community Safety Agents**. It shows how local authorities can aggregate environmental safety data and draft action guidelines safely. By placing security checkpoints at the entry gate and implementing moderator gates before sending broadcasts, EcoGuard ensures high reliability, data protection, and responsible AI practices in public health monitoring.
