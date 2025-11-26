#!/usr/bin/env python3
"""
Demo 5: Banking Incident Response - Interactive CLI with Streaming

A beautiful terminal UI showing LangGraph internals and agent thought processes.

Run with: python demo5_cli.py
"""

import os
import sys
import json
import time
import threading
from typing import Optional, Callable
from datetime import datetime

# Load environment before other imports
from dotenv import load_dotenv
load_dotenv()

if not os.getenv("OPENAI_API_KEY"):
    print("❌ Please set OPENAI_API_KEY in your .env file")
    sys.exit(1)

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.text import Text
from rich import box
from rich.rule import Rule
from rich.syntax import Syntax
from rich.spinner import Spinner
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

try:
    import questionary
    from questionary import Style
    HAS_QUESTIONARY = True
except ImportError:
    HAS_QUESTIONARY = False

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.callbacks import BaseCallbackHandler

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from demo5_scenarios import PREDEFINED_SCENARIOS, SERVICE_TEMPLATES, generate_random_scenario

# Rich console
console = Console()

# Timeout for human input (seconds)
INPUT_TIMEOUT = 60

# Custom questionary style
if HAS_QUESTIONARY:
    custom_style = Style([
        ('qmark', 'fg:cyan bold'),
        ('question', 'fg:white bold'),
        ('answer', 'fg:green bold'),
        ('pointer', 'fg:cyan bold'),
        ('highlighted', 'fg:cyan bold'),
        ('selected', 'fg:green'),
    ])


class StreamingCallback(BaseCallbackHandler):
    """Callback handler that streams LLM output to console."""
    
    def __init__(self, console: Console, agent_name: str, enabled: bool = True):
        self.console = console
        self.agent_name = agent_name
        self.tokens = []
        self.enabled = enabled
        
    def on_llm_new_token(self, token: str, **kwargs):
        """Print each token as it arrives."""
        self.tokens.append(token)
        if self.enabled:
            # Print with delay for visual effect
            self.console.print(token, end="", style="dim white")
            time.sleep(0.05)  # Balanced delay
    
    def on_llm_end(self, response, **kwargs):
        """Called when LLM finishes."""
        if self.enabled:
            self.console.print()  # Newline after streaming


def get_streaming_llm(agent_name: str, stream_to_console: bool = True) -> ChatOpenAI:
    """Get LLM with optional streaming callback."""
    callback = StreamingCallback(console, agent_name, enabled=stream_to_console)
    return ChatOpenAI(
        model="gpt-4o",
        temperature=0,
        streaming=True,
        callbacks=[callback]
    )


def get_quiet_llm() -> ChatOpenAI:
    """Get LLM without streaming (for parallel agents)."""
    return ChatOpenAI(model="gpt-4o", temperature=0)


def timed_input(prompt_func: Callable, timeout: int = INPUT_TIMEOUT, default_action: str = "auto") -> any:
    """
    Run a prompt with timeout. If timeout expires, return default.
    """
    result = [None]
    completed = threading.Event()
    
    def run_prompt():
        try:
            result[0] = prompt_func()
        except Exception:
            result[0] = None
        completed.set()
    
    thread = threading.Thread(target=run_prompt, daemon=True)
    thread.start()
    
    # Show countdown
    start = time.time()
    while not completed.is_set():
        elapsed = time.time() - start
        remaining = timeout - elapsed
        if remaining <= 0:
            console.print(f"\n[yellow]⏰ Timeout! Auto-proceeding with: {default_action}[/yellow]")
            return None
        
        if remaining <= 10 and int(remaining) != int(remaining + 0.5):
            console.print(f"[dim]({int(remaining)}s remaining...)[/dim]", end="\r")
        
        time.sleep(0.1)
    
    return result[0]


def clear_screen():
    """Clear terminal screen."""
    console.clear()


def print_header():
    """Print the app header."""
    header = """
[bold cyan]╔══════════════════════════════════════════════════════════════════════════╗
║              🚨 BANKING INCIDENT RESPONSE SYSTEM 🚨                       ║
║                    LangGraph Multi-Agent Demo                              ║
║                                                                            ║
║  Watch the agents think in real-time • See LangGraph state changes        ║
╚══════════════════════════════════════════════════════════════════════════╝[/bold cyan]
"""
    console.print(header)


def print_langgraph_explainer():
    """Show what LangGraph features we're demonstrating."""
    console.print("\n[bold magenta]🔍 LangGraph Features You'll See:[/bold magenta]\n")
    
    features = [
        ("PARALLEL", "After Triage, 3 agents run simultaneously", "cyan"),
        ("STATE", "Shared state object passed between all agents", "green"),
        ("CONDITIONAL", "Security incidents skip remediation entirely", "yellow"),
        ("INTERRUPT", "Graph pauses for human decision", "red"),
        ("CHECKPOINT", "State is saved, can resume from here", "magenta"),
    ]
    
    for tag, desc, color in features:
        console.print(f"  [{color}]▸ {tag}[/{color}]: {desc}")
    
    console.print()


def show_graph_structure():
    """Display the graph structure."""
    graph_viz = """
[dim]Graph Structure:[/dim]
                         ┌──→ [cyan]Business Impact[/cyan] ──┐
   [green]Triage[/green] ─[PARALLEL]─→ ├──→ [cyan]Technical[/cyan] ────────┼──→ [yellow]JOIN[/yellow] ─→ [red]Remediation[/red] ─→ [red]Escalation[/red] ─→ [magenta]Coordinator[/magenta] ─→ END
                         └──→ [cyan]Comms[/cyan] ────────────┘         ↑__________________|
                                                              [dim](loop on low confidence)[/dim]
"""
    console.print(Panel(graph_viz, title="[bold]LangGraph Flow[/bold]", border_style="blue"))


def select_scenario() -> Optional[dict]:
    """Let user select a scenario."""
    console.print("\n[bold yellow]📋 SELECT INCIDENT SCENARIO[/bold yellow]\n")
    
    choices = []
    for key, scenario in PREDEFINED_SCENARIOS.items():
        name = scenario.get("name", key)
        service = scenario.get("service", "")
        choices.append(f"{name} ({service})")
    
    choices.append("🎲 Generate Random Incident")
    choices.append("❌ Exit")
    
    if HAS_QUESTIONARY:
        answer = questionary.select(
            "Choose a scenario:",
            choices=choices,
            style=custom_style
        ).ask()
        
        if answer is None or "Exit" in answer:
            return None
    else:
        console.print("Choose a scenario:\n")
        for i, choice in enumerate(choices, 1):
            console.print(f"  [cyan]{i}.[/cyan] {choice}")
        
        try:
            idx = int(input("\nEnter number [1]: ") or "1") - 1
            if idx < 0 or idx >= len(choices):
                return None
            answer = choices[idx]
        except (ValueError, KeyboardInterrupt):
            return None
    
    if "Exit" in answer:
        return None
    
    if "Random" in answer:
        return generate_random_incident()
    
    for key, scenario in PREDEFINED_SCENARIOS.items():
        if scenario.get("name", key) in answer:
            return scenario
    
    return None


def generate_random_incident() -> dict:
    """Generate a random incident."""
    console.print("\n[bold yellow]🎲 GENERATING RANDOM INCIDENT[/bold yellow]\n")
    
    with console.status("[bold cyan]AI is creating an incident scenario...[/bold cyan]", spinner="dots"):
        scenario = generate_random_scenario()
    
    return scenario


def display_incident(incident: dict):
    """Display incident details."""
    table = Table(box=None, show_header=False, padding=(0, 2))
    table.add_column("Field", style="cyan")
    table.add_column("Value", style="white")
    
    table.add_row("ID", incident.get("id", "N/A"))
    table.add_row("Service", incident.get("service", "N/A"))
    table.add_row("Alert", incident.get("alert_name", "N/A"))
    table.add_row("Error", incident.get("error_message", "N/A")[:70] + "...")
    
    metrics = incident.get("metrics", {})
    if metrics:
        metrics_str = ", ".join(f"{k}={v}" for k, v in list(metrics.items())[:3])
        table.add_row("Metrics", metrics_str)
    
    oncall = incident.get("oncall", {})
    table.add_row("On-call", f"{oncall.get('engineer', 'N/A')} ({oncall.get('team', 'N/A')})")
    
    name = incident.get("name", incident.get("service", "Incident"))
    console.print(Panel(table, title=f"[bold red]🚨 INCOMING: {name}[/bold red]", border_style="red"))


def show_state_change(node_name: str, state_update: dict):
    """Display a state change from a node."""
    console.print(f"\n[bold green]📝 STATE UPDATE from {node_name}:[/bold green]")
    
    for key, value in state_update.items():
        if key in ["actions_taken", "human_interventions"]:
            continue  # Skip list fields
        if isinstance(value, dict):
            # Pretty print dict
            console.print(f"  [cyan]{key}[/cyan]:")
            for k, v in list(value.items())[:8]:
                if isinstance(v, list):
                    v_str = ", ".join(str(x)[:30] for x in v[:3])
                    if len(v) > 3:
                        v_str += f" ... (+{len(v)-3} more)"
                else:
                    v_str = str(v)
                    if len(v_str) > 80:
                        v_str = v_str[:80] + "..."
                console.print(f"    [dim]{k}:[/dim] {v_str}")
        else:
            v_str = str(value)
            if len(v_str) > 80:
                v_str = v_str[:80] + "..."
            console.print(f"  [cyan]{key}[/cyan]: {v_str}")


def run_agent_with_streaming(agent_name: str, prompt: str, system_msg: str, stream: bool = True) -> dict:
    """Run an agent with optional streaming output and return parsed result."""
    console.print(f"\n[bold blue]{'─'*60}[/bold blue]")
    console.print(f"[bold]{agent_name.upper()} AGENT[/bold] thinking...\n")
    
    if stream:
        llm = get_streaming_llm(agent_name, stream_to_console=True)
    else:
        llm = get_quiet_llm()
    
    response = llm.invoke([
        SystemMessage(content=system_msg),
        HumanMessage(content=prompt)
    ])
    
    # Parse JSON from response
    content = response.content.strip()
    
    # Remove markdown code blocks if present
    if "```json" in content:
        start = content.find("```json") + 7
        end = content.find("```", start)
        if end > start:
            content = content[start:end].strip()
    elif "```" in content:
        start = content.find("```") + 3
        end = content.find("```", start)
        if end > start:
            content = content[start:end].strip()
    
    try:
        result = json.loads(content)
        if stream:
            console.print()  # Newline after streaming
    except:
        result = {"raw": content[:200], "parse_error": True}
        if not stream:
            console.print(f"[dim]{content[:100]}...[/dim]")
    
    return result


def run_agent_quiet(agent_name: str, prompt: str, system_msg: str) -> dict:
    """Run an agent without streaming (for parallel execution)."""
    llm = get_quiet_llm()
    
    response = llm.invoke([
        SystemMessage(content=system_msg),
        HumanMessage(content=prompt)
    ])
    
    content = response.content.strip()
    
    # Remove markdown code blocks
    if "```json" in content:
        start = content.find("```json") + 7
        end = content.find("```", start)
        if end > start:
            content = content[start:end].strip()
    elif "```" in content:
        start = content.find("```") + 3
        end = content.find("```", start)
        if end > start:
            content = content[start:end].strip()
    
    try:
        return json.loads(content)
    except:
        return {"raw": content[:200], "parse_error": True}


# ============================================================================
# AGENT DEFINITIONS (with streaming)
# ============================================================================

def triage_agent(state: dict) -> dict:
    """Triage agent with streaming output - runs alone so streaming is safe."""
    incident = state["incident"]
    
    console.print(f"\n[bold blue]{'─'*60}[/bold blue]")
    console.print(f"[bold]TRIAGE AGENT[/bold] analyzing incident...\n")
    
    prompt = f"""Classify this bank incident.

Service: {incident['service']}
Alert: {incident['alert_name']}  
Error: {incident['error_message']}
Metrics: {json.dumps(incident.get('metrics', {}), indent=2)}

Rules:
- SEVERITY: P1 (critical, >1000 users), P2 (high), P3 (medium), P4 (low)
- TYPE: security (fraud/anomaly), performance (latency), data (corruption), availability (down/errors)
- If service has "fraud" or alert has "anomalous" → TYPE = security

JSON only:
{{"severity": "P1", "type": "availability", "summary": "brief description"}}"""

    llm = get_streaming_llm("Triage", stream_to_console=True)
    response = llm.invoke([
        SystemMessage(content="Bank incident classifier. JSON only, no markdown."),
        HumanMessage(content=prompt)
    ])
    
    content = response.content.strip()
    if "```" in content:
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            content = content[start:end]
    
    try:
        result = json.loads(content)
    except:
        result = {"severity": "P2", "type": "availability", "summary": content[:100]}
    
    # Force security type for security-related services
    if "fraud" in incident['service'].lower() or "security" in incident['service'].lower():
        result["type"] = "security"
    if "anomal" in incident.get('alert_name', '').lower():
        result["type"] = "security"
    
    console.print()
    console.print(f"\n  [bold]Result:[/bold] {result.get('severity')} - {result.get('type')}")
    console.print(f"  [dim]{result.get('summary', '')}[/dim]")
    
    return {
        "triage": result,
        "actions_taken": [f"Triage: {result.get('severity', '?')} - {result.get('type', '?')}"],
        "analysis_attempts": state.get("analysis_attempts", 0) + 1
    }


def business_impact_agent(state: dict) -> dict:
    """Business impact - runs in parallel, no streaming to avoid garbled output."""
    # Print header only once (first parallel agent to run)
    if not state.get("_parallel_header_shown"):
        console.print(f"\n[bold blue]{'─'*60}[/bold blue]")
        console.print("[bold]PARALLEL ANALYSIS[/bold] (3 agents running simultaneously)...\n")
    
    incident = state["incident"]
    triage = state.get("triage", {})
    metrics = incident.get("metrics", {})
    service = incident.get("service", "")
    
    # Pre-calculate values from metrics
    affected_users = (
        metrics.get("affected_users_estimate") or 
        metrics.get("affected_transactions_per_hour") or
        metrics.get("flagged_accounts") or
        metrics.get("failed_logins_per_minute", 0) * 60 or
        metrics.get("requests_per_minute", 0) or
        metrics.get("active_connections", 0) * 10 or  # Estimate for connection pool issues
        1000  # Default estimate
    )
    
    failed_amount = metrics.get("failed_amount_usd", 0)
    error_rate = metrics.get("error_rate", 0)
    latency = metrics.get("latency_p99_ms", 0)
    
    # Calculate revenue impact
    if failed_amount > 0:
        revenue_estimate = f"${failed_amount:,.0f}/hour"
    elif affected_users > 0:
        revenue_estimate = f"${affected_users * 5:,.0f}/hour"
    else:
        revenue_estimate = "$50,000/hour (estimated)"
    
    # SLA breach check
    sla_breach = (
        error_rate > 0.1 or 
        latency > 5000 or 
        metrics.get("healthy_pods", 1) == 0 or
        "exhaust" in incident.get("error_message", "").lower() or
        "down" in incident.get("error_message", "").lower() or
        "timeout" in incident.get("error_message", "").lower()
    )
    
    # Regulatory flags
    reg_flags = []
    if "payment" in service.lower() or "ach" in service.lower() or "transaction" in service.lower():
        reg_flags.append("PCI-DSS")
    if "fraud" in service.lower():
        reg_flags.extend(["AML", "BSA"])
    if "auth" in service.lower():
        reg_flags.append("SOX")
    if not reg_flags:
        reg_flags.append("SLA")
    
    # Build result directly from calculations (more reliable than LLM)
    result = {
        "revenue_impact_per_hour": revenue_estimate,
        "affected_customers": affected_users,
        "sla_breach": sla_breach,
        "regulatory_flags": reg_flags,
        "summary": f"{triage.get('severity', 'P2')} incident affecting {service}, est. {affected_users:,} users impacted"
    }
    
    console.print(f"\n  [green]✓[/green] [bold]BUSINESS IMPACT[/bold]")
    console.print(f"    Revenue Impact: {revenue_estimate}")
    console.print(f"    Affected Customers: {affected_users:,}")
    console.print(f"    SLA Breach: {'Yes' if sla_breach else 'No'}")
    console.print(f"    Regulatory: {', '.join(reg_flags)}")
    
    return {
        "business_impact": result,
        "actions_taken": [f"Business: {revenue_estimate}, {affected_users:,} customers"]
    }


def technical_analysis_agent(state: dict) -> dict:
    """Technical analysis - runs in parallel, no streaming."""
    incident = state["incident"]
    
    prompt = f"""Root cause analysis for bank incident:

Service: {incident['service']}
Error: {incident['error_message']}
Metrics: {json.dumps(incident.get('metrics', {}))}
Recent Deployments: {json.dumps(incident.get('recent_deployments', []))}

Respond with JSON only (no markdown):
{{"root_cause_hypotheses": [{{"cause": "specific cause", "confidence": 0.85}}], "remediation_steps": ["step1", "step2"], "has_runbook": true}}"""

    result = run_agent_quiet("Technical", prompt, "Bank SRE. JSON only, no markdown.")
    
    console.print(f"\n  [green]✓[/green] [bold]TECHNICAL ANALYSIS[/bold]")
    
    # Show all hypotheses
    hyp = result.get("root_cause_hypotheses", [])
    if hyp:
        console.print(f"    Root Cause Hypotheses:")
        for i, h in enumerate(hyp[:3], 1):
            cause = h.get("cause", "Unknown")
            conf = h.get("confidence", 0.5) * 100
            console.print(f"      {i}. {cause} ({conf:.0f}% confidence)")
    
    # Show remediation steps
    steps = result.get("remediation_steps", [])
    if steps:
        console.print(f"    Remediation Steps:")
        for step in steps[:5]:
            console.print(f"      • {step}")
    
    console.print(f"    Has Runbook: {'Yes' if result.get('has_runbook') else 'No'}")
    
    return {
        "technical_analysis": result,
        "actions_taken": ["Technical: Root cause identified"]
    }


def customer_comms_agent(state: dict) -> dict:
    """Customer comms - runs in parallel, no streaming."""
    incident = state["incident"]
    triage = state.get("triage", {})
    
    prompt = f"""Draft incident communications:

Incident: {triage.get('summary', incident['error_message'])}
Severity: {triage.get('severity', 'Unknown')}
Service: {incident.get('service', 'Unknown')}

Respond with JSON only (no markdown):
{{"status_page": "customer-facing message about the issue", "exec_summary": "internal executive summary"}}"""

    result = run_agent_quiet("Comms", prompt, "Bank communications. JSON only, no markdown.")
    
    console.print(f"\n  [green]✓[/green] [bold]CUSTOMER COMMUNICATIONS[/bold]")
    
    status = result.get("status_page", "")
    if status:
        console.print(f"    Status Page Update:")
        # Wrap long text
        for line in status.split(". "):
            if line.strip():
                console.print(f"      {line.strip()}.")
    
    exec_sum = result.get("exec_summary", "")
    if exec_sum:
        console.print(f"    Executive Summary:")
        console.print(f"      {exec_sum}")
    
    return {
        "customer_comms": result,
        "actions_taken": ["Comms: Drafted"]
    }


def remediation_agent(state: dict) -> dict:
    """Remediation with streaming - honors human override."""
    incident = state["incident"]
    triage = state.get("triage", {})
    tech = state.get("technical_analysis", {})
    
    # Check for human override
    override = state.get("human_override", {})
    if override.get("force_auto_remediate"):
        console.print("\n[bold green]✅ HUMAN OVERRIDE: Approved auto-remediation[/bold green]")
        return {
            "remediation": {"can_auto_remediate": True, "confidence": 1.0, "proposed_action": "Human-approved fix", "human_approved": True},
            "needs_reanalysis": False,
            "actions_taken": ["Remediation: HUMAN APPROVED"]
        }
    
    if override.get("force_escalate"):
        console.print("\n[bold yellow]🚨 HUMAN OVERRIDE: Forcing escalation[/bold yellow]")
        return {
            "remediation": {"can_auto_remediate": False, "confidence": 0.0, "reason": "Human requested escalation"},
            "needs_reanalysis": False,
            "actions_taken": ["Remediation: HUMAN ESCALATED"]
        }
    
    # Security check
    if triage.get("type") == "security":
        console.print("\n[bold red]🔐 SECURITY INCIDENT: Auto-remediation blocked[/bold red]")
        return {
            "remediation": {"can_auto_remediate": False, "confidence": 0.0, "reason": "Security requires human review"},
            "needs_reanalysis": False,
            "actions_taken": ["Remediation: Blocked (security)"]
        }
    
    prompt = f"""Evaluate if this incident can be auto-remediated:

Service: {incident['service']}
Error: {incident['error_message']}
Technical Analysis: {json.dumps(tech)}

Criteria:
- >80% confidence with runbook = auto-remediate
- 50-80% = needs approval
- <50% = escalate

Respond with JSON:
{{"can_auto_remediate": true, "confidence": 0.85, "proposed_action": "Enable circuit breaker and restart service", "estimated_time_minutes": 5}}"""

    result = run_agent_with_streaming("Remediation", prompt, "SRE automation expert. JSON only.")
    
    # Ensure confidence is a number
    conf = result.get("confidence", 0.5)
    if isinstance(conf, str):
        try:
            conf = float(conf.replace("%", "")) / 100 if "%" in conf else float(conf)
        except:
            conf = 0.5
    result["confidence"] = conf
    result["can_auto_remediate"] = conf >= 0.8
    
    show_state_change("remediation", {"remediation": result})
    
    needs_reanalysis = conf < 0.5 and state.get("analysis_attempts", 0) < 2
    
    return {
        "remediation": result,
        "needs_reanalysis": needs_reanalysis,
        "actions_taken": [f"Remediation: {conf*100:.0f}% confidence, auto={'Yes' if result['can_auto_remediate'] else 'No'}"]
    }


def escalation_agent(state: dict) -> dict:
    """
    Escalation agent with confidence-based routing:
    - >70%: Auto-remediate only (no escalation)
    - 50-70%: Auto-remediate + escalate as safety net
    - <50%: Escalate only (no auto-remediation)
    - Security: Always escalate to SecOps
    """
    incident = state["incident"]
    triage = state.get("triage", {})
    remediation = state.get("remediation", {})
    
    override = state.get("human_override", {})
    oncall_response = override.get("oncall_response")
    oncall = incident.get("oncall", {})
    
    if oncall_response == "force_auto":
        console.print("\n[bold green]🤖 ON-CALL APPROVED: Force auto-remediation[/bold green]")
        return {
            "escalation": {"should_escalate": False, "level": "none", "reason": "On-call approved auto-fix", "oncall_status": "approved_auto", "auto_remediate": True},
            "actions_taken": ["Escalation: On-call APPROVED AUTO-FIX"]
        }
    elif oncall_response == "acknowledge":
        console.print("\n[bold cyan]👍 ON-CALL ACKNOWLEDGED[/bold cyan]")
        return {
            "escalation": {"should_escalate": True, "level": "oncall", "reason": "Acknowledged", "target": oncall.get("engineer"), "oncall_status": "acknowledged", "auto_remediate": False},
            "actions_taken": ["Escalation: On-call ACKNOWLEDGED"]
        }
    elif oncall_response == "escalate_management":
        console.print("\n[bold yellow]📈 ESCALATING TO MANAGEMENT[/bold yellow]")
        return {
            "escalation": {"should_escalate": True, "level": "management", "reason": "On-call escalated", "target": "management@bank.com", "oncall_status": "escalated", "auto_remediate": False},
            "actions_taken": ["Escalation: To MANAGEMENT"]
        }
    
    # Get metrics
    confidence = remediation.get("confidence", 0)
    incident_type = triage.get("type", "availability")
    
    console.print(f"\n[bold blue]{'─'*60}[/bold blue]")
    console.print(f"[bold]ESCALATION AGENT[/bold] evaluating...\n")
    console.print(f"  Type: {incident_type}")
    console.print(f"  Remediation confidence: {confidence*100:.0f}%")
    
    # Confidence-based routing rules
    console.print(f"\n  [dim]Routing rules:[/dim]")
    console.print(f"  [dim]  >70%: Auto-remediate only[/dim]")
    console.print(f"  [dim]  50-70%: Auto-remediate + escalate (safety net)[/dim]")
    console.print(f"  [dim]  <50%: Escalate only[/dim]")
    console.print(f"  [dim]  Security: Always SecOps[/dim]\n")
    
    if incident_type == "security":
        # Security always escalates to SecOps, no auto-remediation
        level = "secops"
        reason = "Security incident → Always SecOps (no auto-remediation)"
        should_escalate = True
        auto_remediate = False
        console.print(f"  [red]🔐 SECURITY: Escalate to SecOps[/red]")
        
    elif confidence > 0.70:
        # High confidence: Auto-remediate only, no escalation
        level = "none"
        reason = f"High confidence ({confidence*100:.0f}% > 70%) → Auto-remediate only"
        should_escalate = False
        auto_remediate = True
        console.print(f"  [green]✅ HIGH CONFIDENCE: Auto-remediate only[/green]")
        
    elif confidence >= 0.50:
        # Medium confidence: Auto-remediate AND escalate as safety net
        level = "oncall"
        reason = f"Medium confidence ({confidence*100:.0f}% in 50-70%) → Auto-remediate + escalate as safety net"
        should_escalate = True
        auto_remediate = True
        console.print(f"  [yellow]⚠️ MEDIUM CONFIDENCE: Auto-remediate + notify on-call as backup[/yellow]")
        
    else:
        # Low confidence: Escalate only, no auto-remediation
        level = "oncall"
        reason = f"Low confidence ({confidence*100:.0f}% < 50%) → Escalate only (no auto-remediation)"
        should_escalate = True
        auto_remediate = False
        console.print(f"  [red]🚨 LOW CONFIDENCE: Escalate to on-call (no auto-fix)[/red]")
    
    result = {
        "should_escalate": should_escalate,
        "level": level,
        "reason": reason,
        "target": oncall.get("engineer") if should_escalate else None,
        "auto_remediate": auto_remediate
    }
    
    show_state_change("escalation", {"escalation": result})
    
    action_desc = []
    if auto_remediate:
        action_desc.append("AUTO-REMEDIATE")
    if should_escalate:
        action_desc.append(f"ESCALATE to {level}")
    
    return {
        "escalation": result,
        "actions_taken": [f"Escalation: {' + '.join(action_desc)} - {reason}"]
    }


def coordinator_agent(state: dict) -> dict:
    """Final coordinator - synthesizes escalation decision."""
    escalation = state.get("escalation", {})
    remediation = state.get("remediation", {})
    incident = state["incident"]
    triage = state.get("triage", {})
    business = state.get("business_impact", {})
    
    console.print(f"\n[bold blue]{'─'*60}[/bold blue]")
    console.print(f"[bold]COORDINATOR[/bold] making final decision...\n")
    
    # New logic based on escalation agent's decision
    auto_remediate = escalation.get("auto_remediate", False)
    should_escalate = escalation.get("should_escalate", False)
    level = escalation.get("level", "none")
    
    # Build final decision string
    decisions = []
    if auto_remediate:
        decisions.append("AUTO-REMEDIATE")
    if should_escalate:
        decisions.append(f"ESCALATE-{level.upper()}")
    
    if not decisions:
        final_decision = "escalate-oncall"  # Fallback
    else:
        final_decision = " + ".join(decisions)
    
    # Display decision with appropriate color
    if auto_remediate and not should_escalate:
        color = "green"
        console.print(f"  [bold {color}]🤖 {final_decision}[/bold {color}]")
        console.print(f"  [dim]High confidence - auto-fixing without escalation[/dim]")
    elif auto_remediate and should_escalate:
        color = "yellow"
        console.print(f"  [bold {color}]🤖📟 {final_decision}[/bold {color}]")
        console.print(f"  [dim]Medium confidence - auto-fixing with on-call notified as backup[/dim]")
    else:
        color = "cyan"
        console.print(f"  [bold {color}]📟 {final_decision}[/bold {color}]")
        console.print(f"  [dim]Low confidence or security - human handling required[/dim]")
    
    report = {
        "id": incident.get("id"),
        "severity": triage.get("severity"),
        "type": triage.get("type"),
        "summary": triage.get("summary"),
        "decision": final_decision,
        "auto_remediate": auto_remediate,
        "business_impact": business.get("revenue_impact_per_hour"),
        "affected_customers": business.get("affected_customers"),
        "escalation_target": escalation.get("target"),
        "oncall_status": escalation.get("oncall_status"),
        "analysis_attempts": state.get("analysis_attempts", 1)
    }
    
    return {
        "final_decision": final_decision,
        "incident_report": report,
        "actions_taken": [f"Final: {final_decision}"]
    }


def parallel_join(state: dict) -> dict:
    """Sync point after parallel execution."""
    console.print(f"\n[bold blue]{'─'*60}[/bold blue]")
    console.print("[bold magenta]⏳ PARALLEL JOIN COMPLETE[/bold magenta]")
    console.print("[dim]LangGraph waited for all 3 analysis agents to complete before continuing[/dim]")
    return {}


# ============================================================================
# GRAPH BUILDER
# ============================================================================

def build_graph():
    """Build the LangGraph with interrupts."""
    from typing import TypedDict, Annotated
    import operator
    
    class IncidentState(TypedDict):
        incident: dict
        triage: dict
        business_impact: dict
        technical_analysis: dict
        customer_comms: dict
        remediation: dict
        escalation: dict
        final_decision: str
        incident_report: dict
        actions_taken: Annotated[list, operator.add]
        human_override: dict
        human_interventions: Annotated[list, operator.add]
        analysis_attempts: int
        needs_reanalysis: bool
    
    def route_after_join(state):
        if state.get("triage", {}).get("type") == "security":
            console.print("\n[bold red]→ CONDITIONAL EDGE: Security detected, skipping remediation[/bold red]")
            return "escalation"
        return "remediation"
    
    def route_after_remediation(state):
        if state.get("needs_reanalysis"):
            console.print("\n[bold yellow]→ CYCLE: Low confidence, looping back to triage[/bold yellow]")
            return "triage"
        return "escalation"
    
    graph = StateGraph(IncidentState)
    
    graph.add_node("triage", triage_agent)
    graph.add_node("business_impact", business_impact_agent)
    graph.add_node("technical", technical_analysis_agent)
    graph.add_node("comms", customer_comms_agent)
    graph.add_node("join", parallel_join)
    graph.add_node("remediation", remediation_agent)
    graph.add_node("escalation", escalation_agent)
    graph.add_node("coordinator", coordinator_agent)
    
    graph.set_entry_point("triage")
    
    # Parallel fan-out
    graph.add_edge("triage", "business_impact")
    graph.add_edge("triage", "technical")
    graph.add_edge("triage", "comms")
    
    # Parallel join
    graph.add_edge("business_impact", "join")
    graph.add_edge("technical", "join")
    graph.add_edge("comms", "join")
    
    # Conditional routing
    graph.add_conditional_edges("join", route_after_join, {"remediation": "remediation", "escalation": "escalation"})
    graph.add_conditional_edges("remediation", route_after_remediation, {"triage": "triage", "escalation": "escalation"})
    
    graph.add_edge("escalation", "coordinator")
    graph.add_edge("coordinator", END)
    
    memory = MemorySaver()
    app = graph.compile(checkpointer=memory, interrupt_before=["remediation", "escalation"])
    
    return app, memory


# ============================================================================
# CHECKPOINT HANDLERS
# ============================================================================

def remediation_checkpoint(state: dict) -> dict:
    """Human decision at remediation checkpoint."""
    console.print("\n")
    console.print(Panel(
        "[bold yellow]⏸ CHECKPOINT: Remediation Decision Required[/bold yellow]\n\n"
        f"[dim]You have {INPUT_TIMEOUT} seconds to respond, or it will auto-proceed.[/dim]",
        border_style="yellow"
    ))
    
    tech = state.get("technical_analysis", {})
    business = state.get("business_impact", {})
    triage = state.get("triage", {})
    
    # Summary table
    table = Table(box=box.ROUNDED, title="Analysis Summary", width=100)
    table.add_column("Metric", style="cyan", width=20)
    table.add_column("Value", style="white", width=75)
    
    table.add_row("Severity", triage.get("severity", "?"))
    table.add_row("Type", triage.get("type", "?"))
    table.add_row("Summary", triage.get("summary", "N/A"))
    table.add_row("Revenue Impact", str(business.get("revenue_impact_per_hour", "Unknown")))
    table.add_row("Affected Customers", str(business.get("affected_customers", "Unknown")))
    table.add_row("SLA Breach", "Yes" if business.get("sla_breach") else "No")
    
    hyp = tech.get("root_cause_hypotheses", [])
    if hyp:
        table.add_row("Root Cause", hyp[0].get("cause", "Unknown"))
        table.add_row("Confidence", f"{hyp[0].get('confidence', 0)*100:.0f}%")
    
    # Show remediation steps
    steps = tech.get("remediation_steps", [])
    if steps:
        table.add_row("Suggested Actions", "\n".join(f"• {s}" for s in steps[:5]))
    
    table.add_row("Has Runbook", "Yes" if tech.get("has_runbook") else "No")
    
    console.print(table)
    
    choices = [
        ("approve", "✅ Approve Auto-Remediation"),
        ("escalate", "🚨 Force Escalation"),
        ("reanalyze", "🔄 Request Re-analysis"),
        ("auto", "➡️  Let Agent Decide")
    ]
    
    def prompt_user():
        if HAS_QUESTIONARY:
            answer = questionary.select(
                "What should we do?",
                choices=[c[1] for c in choices],
                style=custom_style
            ).ask()
            for key, label in choices:
                if label == answer:
                    return key
            return "auto"
        else:
            console.print("\nOptions:")
            for i, (_, label) in enumerate(choices, 1):
                console.print(f"  {i}. {label}")
            idx = int(input("Choice [4]: ") or "4") - 1
            return choices[max(0, min(idx, 3))][0]
    
    result = timed_input(prompt_user, INPUT_TIMEOUT, "auto-decide")
    
    if result == "approve":
        return {"force_auto_remediate": True}
    elif result == "escalate":
        return {"force_escalate": True}
    elif result == "reanalyze":
        return {"request_reanalysis": True}
    return {}


def escalation_checkpoint(state: dict) -> dict:
    """On-call response simulation - SKIP if auto-remediation already approved."""
    
    # Check if user already approved auto-remediation
    override = state.get("human_override", {})
    if override.get("force_auto_remediate"):
        console.print("\n[bold green]⏩ SKIPPING ESCALATION: Auto-remediation already approved[/bold green]")
        return {}  # No further override needed, let escalation agent handle it
    
    remediation = state.get("remediation", {})
    conf = remediation.get("confidence", 0)
    
    # If confidence > 70%, auto-remediate without asking
    if conf > 0.70 and not override.get("force_escalate"):
        console.print(f"\n[bold green]⏩ HIGH CONFIDENCE ({conf*100:.0f}%): Auto-remediating without escalation[/bold green]")
        return {"oncall_response": "force_auto"}
    
    console.print("\n")
    console.print(Panel(
        "[bold yellow]⏸ CHECKPOINT: On-Call Response[/bold yellow]\n\n"
        f"[dim]Confidence {conf*100:.0f}% - needs human decision. {INPUT_TIMEOUT}s timeout.[/dim]",
        border_style="yellow"
    ))
    
    tech = state.get("technical_analysis", {})
    triage = state.get("triage", {})
    incident = state.get("incident", {})
    
    table = Table(box=box.ROUNDED, title="Remediation Evaluation", width=100)
    table.add_column("Metric", style="cyan", width=20)
    table.add_column("Value", style="white", width=75)
    
    table.add_row("Incident", f"{incident.get('service', 'Unknown')} - {triage.get('summary', 'Unknown')}")
    table.add_row("Severity", triage.get("severity", "?"))
    table.add_row("Confidence", f"{conf*100:.0f}%")
    table.add_row("Can Auto-Fix", "Yes" if remediation.get("can_auto_remediate") else "No")
    table.add_row("Proposed Action", remediation.get("proposed_action", "N/A"))
    
    if remediation.get("estimated_time_minutes"):
        table.add_row("Estimated Time", f"{remediation.get('estimated_time_minutes')} minutes")
    
    steps = tech.get("remediation_steps", [])
    if steps:
        table.add_row("Remediation Steps", "\n".join(f"• {s}" for s in steps[:5]))
    
    console.print(table)
    
    choices = [
        ("acknowledge", "👍 Acknowledge"),
        ("force_auto", "🤖 Force Auto-Fix"),
        ("escalate_management", "📈 Escalate to Management"),
        ("auto", "➡️  Auto-decide")
    ]
    
    def prompt_user():
        if HAS_QUESTIONARY:
            answer = questionary.select(
                "On-call response:",
                choices=[c[1] for c in choices],
                style=custom_style
            ).ask()
            for key, label in choices:
                if label == answer:
                    return key
            return "auto"
        else:
            console.print("\nOptions:")
            for i, (_, label) in enumerate(choices, 1):
                console.print(f"  {i}. {label}")
            idx = int(input("Choice [4]: ") or "4") - 1
            return choices[max(0, min(idx, 3))][0]
    
    result = timed_input(prompt_user, INPUT_TIMEOUT, "auto-decide")
    
    if result and result != "auto":
        return {"oncall_response": result}
    return {}


def display_final_report(state: dict):
    """Display final report."""
    report = state.get("incident_report", {})
    comms = state.get("customer_comms", {})
    business = state.get("business_impact", {})
    tech = state.get("technical_analysis", {})
    
    console.print("\n")
    console.print(Rule("[bold green]✅ INCIDENT RESPONSE COMPLETE[/bold green]", style="green"))
    
    decision = report.get("decision", "unknown").upper()
    auto_remediate = report.get("auto_remediate", False)
    
    if "SECOPS" in decision:
        color, icon = "red", "🔐"
        subtitle = "Security team handling"
    elif auto_remediate and "ESCALATE" not in decision:
        color, icon = "green", "🤖"
        subtitle = "High confidence auto-fix"
    elif auto_remediate and "ESCALATE" in decision:
        color, icon = "yellow", "🤖📟"
        subtitle = "Auto-fix with on-call backup"
    elif "MANAGEMENT" in decision:
        color, icon = "yellow", "📈"
        subtitle = "Management escalation"
    else:
        color, icon = "cyan", "📟"
        subtitle = "On-call handling"
    
    console.print(Panel(
        f"[bold {color}]{icon} {decision}[/bold {color}]\n[dim]{subtitle}[/dim]",
        title="Final Decision",
        border_style=color
    ))
    
    # Incident Report Table
    table = Table(box=box.ROUNDED, title="Incident Report", width=100)
    table.add_column("Field", style="cyan", width=20)
    table.add_column("Value", style="white", width=75)
    
    table.add_row("ID", report.get("id", "N/A"))
    table.add_row("Severity", report.get("severity", "N/A"))
    table.add_row("Type", report.get("type", "N/A"))
    table.add_row("Summary", report.get("summary", "N/A"))
    table.add_row("Business Impact", str(business.get("revenue_impact_per_hour", "N/A")))
    table.add_row("Affected Customers", str(business.get("affected_customers", "N/A")))
    
    # Root cause
    hyp = tech.get("root_cause_hypotheses", [])
    if hyp:
        table.add_row("Root Cause", hyp[0].get("cause", "Unknown"))
    
    if report.get("escalation_target"):
        table.add_row("Escalated To", report.get("escalation_target"))
    if report.get("oncall_status"):
        table.add_row("On-Call Status", report.get("oncall_status"))
    table.add_row("Analysis Cycles", str(report.get("analysis_attempts", 1)))
    
    console.print(table)
    
    # Customer Status Page Update
    status_page = comms.get("status_page", "")
    if status_page:
        console.print("\n")
        console.print(Panel(
            f"[white]{status_page}[/white]",
            title="[bold]📢 Customer Status Page Update[/bold]",
            border_style="blue",
            width=100
        ))
    
    # Executive Summary
    exec_summary = comms.get("exec_summary", "")
    if exec_summary:
        console.print("\n")
        console.print(Panel(
            f"[white]{exec_summary}[/white]",
            title="[bold]📧 Executive Summary (Internal Email)[/bold]",
            border_style="magenta",
            width=100
        ))
    
    # Audit Trail
    console.print("\n[bold]📜 Audit Trail:[/bold]")
    # Deduplicate actions
    seen = set()
    for action in state.get("actions_taken", []):
        if action not in seen:
            console.print(f"  [dim]•[/dim] {action}")
            seen.add(action)


def run_incident(incident: dict):
    """Run incident through pipeline."""
    console.print("\n")
    display_incident(incident)
    show_graph_structure()
    
    console.print("\n[bold cyan]🚀 Starting LangGraph execution...[/bold cyan]")
    console.print("[dim]Watch the agents think in real-time below[/dim]\n")
    
    app, memory = build_graph()
    
    state = {
        "incident": incident,
        "triage": {},
        "business_impact": {},
        "technical_analysis": {},
        "customer_comms": {},
        "remediation": {},
        "escalation": {},
        "final_decision": "",
        "incident_report": {},
        "actions_taken": [],
        "human_override": {},
        "human_interventions": [],
        "analysis_attempts": 0,
        "needs_reanalysis": False
    }
    
    config = {"configurable": {"thread_id": incident.get("id", "demo")}}
    
    while True:
        try:
            for chunk in app.stream(state if state.get("analysis_attempts", 0) == 0 else None, config, stream_mode="updates"):
                for node_name, node_output in chunk.items():
                    pass  # Agents handle their own output
        except Exception as e:
            if "interrupt" not in str(e).lower():
                console.print(f"[red]Error: {e}[/red]")
        
        graph_state = app.get_state(config)
        state = dict(graph_state.values)
        
        if graph_state.next:
            checkpoint = graph_state.next[0]
            
            if checkpoint == "remediation":
                override = remediation_checkpoint(state)
                if override:
                    state["human_override"] = override
                    state["human_interventions"] = state.get("human_interventions", []) + [override]
                    app.update_state(config, state)
            
            elif checkpoint == "escalation":
                override = escalation_checkpoint(state)
                if override:
                    state["human_override"] = override
                    state["human_interventions"] = state.get("human_interventions", []) + [override]
                    app.update_state(config, state)
        else:
            break
    
    final_state = app.get_state(config).values
    display_final_report(final_state)


def main():
    """Main entry point."""
    clear_screen()
    print_header()
    print_langgraph_explainer()
    
    while True:
        scenario = select_scenario()
        
        if scenario is None:
            console.print("\n[bold cyan]👋 Goodbye![/bold cyan]\n")
            break
        
        try:
            run_incident(scenario)
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted[/yellow]")
        
        console.print("\n")
        if HAS_QUESTIONARY:
            again = questionary.confirm("Run another scenario?", style=custom_style).ask()
        else:
            again = input("Run another scenario? [Y/n]: ").lower() != "n"
        
        if not again:
            console.print("\n[bold cyan]👋 Goodbye![/bold cyan]\n")
            break
        
        clear_screen()
        print_header()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[bold cyan]👋 Goodbye![/bold cyan]\n")
