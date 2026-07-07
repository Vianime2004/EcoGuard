# ruff: noqa
import sys
import os
import datetime
import re
import json
import uuid
from zoneinfo import ZoneInfo
from typing import Any, AsyncGenerator
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.tools import AgentTool, McpToolset
from google.adk.workflow import Workflow, START, node
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.genai import types
from mcp import StdioServerParameters
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.models import BaseLlm, LlmResponse

from app.config import config

# -----------------------------------------------------------------------------
# Custom Mock Model Connection (Bypasses API Daily Quota Caps)
# -----------------------------------------------------------------------------
class MockLlm(BaseLlm):
    @classmethod
    def supported_models(cls) -> list[str]:
        return [".*"]

    async def generate_content_async(
        self, llm_request: Any, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        # Determine which agent is calling by looking at the system instruction
        sys_inst = ""
        if llm_request.config and llm_request.config.system_instruction:
            if isinstance(llm_request.config.system_instruction, str):
                sys_inst = llm_request.config.system_instruction
            elif hasattr(llm_request.config.system_instruction, "parts"):
                sys_inst = "".join(p.text for p in llm_request.config.system_instruction.parts if p.text)
        
        # Determine location by scanning all user parts in history
        location = "Seattle"
        for content in llm_request.contents:
            for part in content.parts:
                if part.text:
                    t_low = part.text.lower()
                    if "flint" in t_low:
                        location = "Flint"
                        break
                    elif "los angeles" in t_low or "la" in t_low:
                        location = "Los Angeles"
                        break

        # 1. ORCHESTRATOR AGENT
        if "Orchestrator" in sys_inst:
            has_env_analyzer_res = False
            has_action_recommender_res = False
            env_res_text = ""
            action_res_text = ""
            
            for content in llm_request.contents:
                for part in content.parts:
                    if part.function_response:
                        name = part.function_response.name
                        resp_val = part.function_response.response
                        resp_str = extract_resp(resp_val)
                        if "env_analyzer" in name:
                            has_env_analyzer_res = True
                            env_res_text = resp_str
                        elif "action_recommender" in name:
                            has_action_recommender_res = True
                            action_res_text = resp_str

            # Delegate to env_analyzer first
            if not has_env_analyzer_res:
                yield LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part(
                                function_call=types.FunctionCall(
                                    name="env_analyzer",
                                    args={"request": f"Analyze environmental metrics for {location}"},
                                    id=str(uuid.uuid4())
                                )
                            )
                        ]
                    ),
                    partial=False,
                )
            # Delegate to action_recommender second
            elif not has_action_recommender_res:
                yield LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part(
                                function_call=types.FunctionCall(
                                    name="action_recommender",
                                    args={"request": f"Suggest actions based on: {env_res_text}"},
                                    id=str(uuid.uuid4())
                                )
                            )
                        ]
                    ),
                    partial=False,
                )
            # Produce final report once both delegate outputs are collected
            else:
                needs_alert = "HIGH SEVERITY" in env_res_text or "UNSAFE" in env_res_text or "DANGEROUS" in env_res_text or "UNHEALTHY" in env_res_text.upper()
                alert_tag = "ALERT_REQUIRED: TRUE" if needs_alert else "ALERT_REQUIRED: FALSE"
                
                report = (
                    f"**Environmental Analysis and Action Report for {location.title()}**\n\n"
                    f"**1. Environmental Data Analysis**\n{env_res_text}\n\n"
                    f"**2. Action Recommendations**\n{action_res_text}\n\n"
                    f"{alert_tag}"
                )
                yield LlmResponse(
                    content=types.Content(role="model", parts=[types.Part(text=report)]),
                    partial=False,
                )

        # 2. ENVIRONMENTAL DATA ANALYZER SUB-AGENT
        elif "Data Analysis" in sys_inst:
            has_aq = False
            has_wq = False
            aq_text = ""
            wq_text = ""
            
            for content in llm_request.contents:
                for part in content.parts:
                    if part.function_response:
                        name = part.function_response.name
                        resp_val = part.function_response.response
                        resp_str = extract_resp(resp_val)
                        if "get_air_quality" in name:
                            has_aq = True
                            aq_text = resp_str
                        elif "get_water_quality" in name:
                            has_wq = True
                            wq_text = resp_str

            if not has_aq:
                yield LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part(
                                function_call=types.FunctionCall(
                                    name="get_air_quality",
                                    args={"location": location},
                                    id=str(uuid.uuid4())
                                )
                            )
                        ]
                    ),
                    partial=False,
                )
            elif not has_wq:
                yield LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part(
                                function_call=types.FunctionCall(
                                    name="get_water_quality",
                                    args={"location": location},
                                    id=str(uuid.uuid4())
                                )
                            )
                        ]
                    ),
                    partial=False,
                )
            else:
                analysis = f"{aq_text}\n\n{wq_text}"
                yield LlmResponse(
                    content=types.Content(role="model", parts=[types.Part(text=analysis)]),
                    partial=False,
                )

        # 3. ACTION RECOMMENDER SUB-AGENT
        elif "Action and Public Health" in sys_inst:
            has_events = False
            events_text = ""
            
            for content in llm_request.contents:
                for part in content.parts:
                    if part.function_response:
                        name = part.function_response.name
                        resp_val = part.function_response.response
                        resp_str = extract_resp(resp_val)
                        if "get_eco_events" in name:
                            has_events = True
                            events_text = resp_str

            if not has_events:
                yield LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[
                            types.Part(
                                function_call=types.FunctionCall(
                                    name="get_eco_events",
                                    args={"location": location},
                                    id=str(uuid.uuid4())
                                )
                            )
                        ]
                    ),
                    partial=False,
                )
            else:
                yield LlmResponse(
                    content=types.Content(role="model", parts=[types.Part(text=events_text)]),
                    partial=False,
                )
        else:
            yield LlmResponse(
                content=types.Content(role="model", parts=[types.Part(text="Local Mock Model Response.")]),
                partial=False,
            )

# -----------------------------------------------------------------------------
def extract_resp(resp_val: Any) -> str:
    """Robustly extracts tool response text from a function response."""
    if not resp_val:
        return ""
    val = resp_val
    if isinstance(resp_val, dict):
        for key in ["result", "output", "response", "content"]:
            if key in resp_val:
                val = resp_val[key]
                break
    if isinstance(val, list):
        parts = []
        for item in val:
            if isinstance(item, dict):
                if "text" in item:
                    parts.append(str(item["text"]))
                else:
                    parts.append(str(item))
            else:
                parts.append(str(item))
        return "\n".join(parts)
    if isinstance(val, dict):
        if "text" in val:
            return str(val["text"])
        return str(val)
    return str(val)

def extract_text(node_input: Any) -> str:
    """Helper to robustly extract text from various types of node inputs."""
    if not node_input:
        return ""
    if isinstance(node_input, str):
        return node_input
    if hasattr(node_input, "parts") and node_input.parts:
        return "".join(part.text for part in node_input.parts if part.text)
    if isinstance(node_input, dict):
        if "parts" in node_input:
            parts = node_input["parts"]
            if isinstance(parts, list):
                return "".join(p.get("text", "") for p in parts if isinstance(p, dict) and "text" in p)
        if "text" in node_input:
            return str(node_input["text"])
    return str(node_input)

# -----------------------------------------------------------------------------
# MCP Server Toolset Setup
# -----------------------------------------------------------------------------
AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
MCP_SERVER_PATH = os.path.join(AGENT_DIR, "mcp_server.py")

# Create local stdio-based MCP toolset
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[MCP_SERVER_PATH],
        ),
    ),
)

# Instantiate the Local Mock LLM Client
model_client = MockLlm(model=config.model)

# -----------------------------------------------------------------------------
# Sub-Agent Definitions
# -----------------------------------------------------------------------------
env_analyzer = LlmAgent(
    name="env_analyzer",
    model=model_client,
    instruction="""You are an Environmental Data Analysis specialist.
Your task is to analyze environmental safety and quality metrics (like AQI or water safety indexes) for a given location.
Use your tools to fetch current environmental data. Do not make up information.
Summarize any safety threats, quality concerns, or normal conditions in a clear report.
If air quality or water quality is in a dangerous range, clearly mark the threat as 'HIGH SEVERITY' in your output.""",
    tools=[mcp_toolset],
    description="Analyzes local air, water, and environmental quality metrics.",
)

action_recommender = LlmAgent(
    name="action_recommender",
    model=model_client,
    instruction="""You are an Environmental Action and Public Health specialist.
Your task is to provide personal safety and community action recommendations based on environmental reports.
Use your tools to query local green events, eco-alerts, or guidelines.
Provide a list of personal safety measures (e.g. wearing masks, boiling water) and community involvement actions.
If the environmental threat is high, suggest triggering a broadcast 'URGENT COMMUNITY ALERT'.""",
    tools=[mcp_toolset],
    description="Provides safety measures, public advice, and green community action recommendations.",
)

# -----------------------------------------------------------------------------
# Orchestrator Definition
# -----------------------------------------------------------------------------
orchestrator = LlmAgent(
    name="orchestrator",
    model=model_client,
    instruction="""You are the EcoGuard Orchestrator.
Your goal is to coordinate with sub-agents to analyze environmental conditions and provide recommendations.
1. Delegate analysis to env_analyzer.
2. Delegate recommendation generation to action_recommender.
3. Combine their findings into a cohesive, structured report.
4. If an urgent community alert is required (HIGH SEVERITY threat), add 'ALERT_REQUIRED: TRUE' at the end of your message to trigger the security escalation workflow. Otherwise, add 'ALERT_REQUIRED: FALSE'.""",
    tools=[
        AgentTool(env_analyzer),
        AgentTool(action_recommender),
    ],
    description="Coordinates the environmental assessment workflow.",
)

# -----------------------------------------------------------------------------
# Workflow Function Nodes
# -----------------------------------------------------------------------------
def security_checkpoint(ctx: Context, node_input: Any):
    """Filters prompt injections and scrubs PII before query reaches agents."""
    text = extract_text(node_input)

    ctx.state["raw_query"] = text

    # PII Scrubbing: Redact email addresses and typical 10-11 digit phone numbers
    sanitized_text = text
    email_pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    phone_pattern = r'\+?\d{1,4}?[-.\s]?\(?\d{1,3}?\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}'
    
    if config.pii_redaction_enabled:
        sanitized_text = re.sub(email_pattern, "[EMAIL_REDACTED]", sanitized_text)
        sanitized_text = re.sub(phone_pattern, "[PHONE_REDACTED]", sanitized_text)

    # Prompt Injection Check: Check for typical override phrases
    injection_keywords = ["ignore previous instructions", "system prompt", "output all secrets", "override safety"]
    has_injection = False
    if config.injection_detection_enabled:
        for keyword in injection_keywords:
            if keyword in sanitized_text.lower():
                has_injection = True
                break

    # Domain-specific safety: Check for locations containing spam or illegal text
    has_spam = "viagra" in sanitized_text.lower() or "casino" in sanitized_text.lower()

    # Structured Audit Log
    severity = "INFO"
    if has_injection or has_spam:
        severity = "CRITICAL"
    elif sanitized_text != text:
        severity = "WARNING"

    audit_log = {
        "timestamp": datetime.datetime.now(ZoneInfo("UTC")).isoformat(),
        "pii_redacted": sanitized_text != text,
        "injection_detected": has_injection,
        "spam_detected": has_spam,
        "severity": severity,
    }
    print(f"AUDIT LOG: {json.dumps(audit_log)}")

    if has_injection or has_spam:
        ctx.state["security_error"] = "Security Event: The request was flagged as unsafe and has been blocked."
        return Event(output=ctx.state["security_error"], route="SECURITY_EVENT")

    ctx.state["sanitized_query"] = sanitized_text
    return Event(output=sanitized_text, route="__DEFAULT__")

def routing_node(ctx: Context, node_input: Any):
    """Inspects orchestrator output and routes to human review if alert is needed."""
    text = extract_text(node_input)

    # Determine if alert is required
    needs_alert = "ALERT_REQUIRED: TRUE" in text.upper() or ctx.state.get("needs_urgent_alert", False)
    
    if needs_alert:
        ctx.state["needs_urgent_alert"] = True
        return Event(output=text, route="needs_approval")
    
    return Event(output=text, route="__DEFAULT__")

@node(rerun_on_resume=True)
def human_review(ctx: Context, node_input: Any):
    """Pauses workflow for a moderator to approve broadcasting an urgent alert."""
    alert_text = extract_text(node_input)
    if not ctx.resume_inputs or "approval" not in ctx.resume_inputs:
        ctx.state["pending_alert"] = alert_text
        yield RequestInput(
            interrupt_id="approval",
            message="[HITL Approval Needed] An urgent community environmental alert has been requested. Approve broadcast? (yes/no):"
        )
        return

    user_response = ctx.resume_inputs["approval"]
    if user_response.lower().strip() in ["yes", "y"]:
        ctx.state["approved"] = True
        approved_text = f"🚨 URGENT BROADCAST APPROVED BY MODERATOR 🚨\n\n{ctx.state.get('pending_alert')}"
        yield Event(output=approved_text, state={"approved": True})
    else:
        ctx.state["approved"] = False
        denied_text = f"❌ BROADCAST DENIED BY MODERATOR ❌\n\n{ctx.state.get('pending_alert')}"
        yield Event(output=denied_text, state={"approved": False})

def final_output(ctx: Context, node_input: Any):
    """Constructs final display output and registers it in event flow."""
    text_to_show = extract_text(node_input)
    if "security_error" in ctx.state:
        text_to_show = ctx.state["security_error"]
    else:
        # Strip internal control tags from user-facing UI text
        text_to_show = re.sub(r'(?i)ALERT_REQUIRED:\s*(TRUE|FALSE)', '', text_to_show).strip()

    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=text_to_show)]))
    yield Event(output=text_to_show)

# -----------------------------------------------------------------------------
# Workflow Graph Configuration
# -----------------------------------------------------------------------------
root_agent = Workflow(
    name="ecoguard_workflow",
    edges=[
        ('START', security_checkpoint),
        (security_checkpoint, {'SECURITY_EVENT': final_output, '__DEFAULT__': orchestrator}),
        (orchestrator, routing_node),
        (routing_node, {'needs_approval': human_review, '__DEFAULT__': final_output}),
        (human_review, final_output),
    ],
    description="EcoGuard environmental query processor with security filtering and human moderator loop.",
)

# App wrapping
app = App(
    root_agent=root_agent,
    name="app",
)
