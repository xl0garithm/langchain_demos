"""
Demo 5: Banking Incident Response - Scenario Generator

Predefined scenarios and LLM-powered random incident generator.
"""

import json
from datetime import datetime
from typing import Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage


# Predefined scenarios for quick testing
PREDEFINED_SCENARIOS = {
    "payment_failure": {
        "id": "INC-2024-0115-001",
        "name": "Payment Gateway Failure",
        "service": "payment-gateway",
        "alert_name": "HighErrorRate",
        "error_message": "Connection timeout to card processor - Visa endpoint unreachable",
        "triggered_at": datetime.now().isoformat(),
        "metrics": {
            "error_rate": 0.45,
            "latency_p99_ms": 12500,
            "affected_transactions_per_hour": 2400,
            "failed_amount_usd": 1250000
        },
        "recent_deployments": [
            {"service": "payment-gateway", "version": "2.4.1", "deployed_at": "2h ago"}
        ],
        "oncall": {"team": "payments", "engineer": "alice@bank.com"}
    },
    
    "api_latency": {
        "id": "INC-2024-0115-002",
        "name": "API Latency Spike",
        "service": "mobile-banking-api",
        "alert_name": "LatencyThresholdExceeded",
        "error_message": "p99 latency exceeded 5000ms threshold for /accounts/balance endpoint",
        "triggered_at": datetime.now().isoformat(),
        "metrics": {
            "latency_p99_ms": 8500,
            "latency_p50_ms": 2100,
            "requests_per_minute": 15000,
            "affected_users_estimate": 45000
        },
        "recent_deployments": [],
        "oncall": {"team": "mobile", "engineer": "bob@bank.com"}
    },
    
    "security_alert": {
        "id": "INC-2024-0115-003",
        "name": "Fraud Detection Alert",
        "service": "fraud-detection",
        "alert_name": "AnomalousTransactionPattern",
        "error_message": "Unusual transaction velocity detected - 47 accounts with >10 transactions in 5 minutes",
        "triggered_at": datetime.now().isoformat(),
        "metrics": {
            "flagged_accounts": 47,
            "suspicious_transactions": 523,
            "total_amount_usd": 89000,
            "geographic_anomaly": True
        },
        "recent_deployments": [],
        "oncall": {"team": "secops", "engineer": "security-team@bank.com"}
    },
    
    "database_replication": {
        "id": "INC-2024-0115-004",
        "name": "Database Replication Lag",
        "service": "account-database",
        "alert_name": "ReplicationLagHigh",
        "error_message": "Primary-replica replication lag exceeded 30 seconds",
        "triggered_at": datetime.now().isoformat(),
        "metrics": {
            "replication_lag_seconds": 45,
            "write_iops": 15000,
            "disk_usage_percent": 78,
            "affected_tables": 12
        },
        "recent_deployments": [
            {"service": "account-service", "version": "3.1.0", "deployed_at": "4h ago"}
        ],
        "oncall": {"team": "data", "engineer": "carol@bank.com"}
    },
    
    "auth_service_down": {
        "id": "INC-2024-0115-005",
        "name": "Authentication Service Outage",
        "service": "auth-service",
        "alert_name": "ServiceHealthCheckFailed",
        "error_message": "All auth-service pods failing health checks - users cannot login",
        "triggered_at": datetime.now().isoformat(),
        "metrics": {
            "healthy_pods": 0,
            "total_pods": 5,
            "failed_logins_per_minute": 2400,
            "affected_users_estimate": 150000
        },
        "recent_deployments": [
            {"service": "auth-service", "version": "2.8.0", "deployed_at": "30m ago"}
        ],
        "oncall": {"team": "identity", "engineer": "dave@bank.com"}
    }
}


# Service types and their characteristics for random generation
SERVICE_TEMPLATES = {
    "payments": {
        "services": ["payment-gateway", "transaction-processor", "wire-transfer-service", "ach-processor"],
        "alerts": ["HighErrorRate", "TransactionTimeout", "ProcessingDelayed", "ConnectionPoolExhausted"],
        "oncall_team": "payments"
    },
    "mobile": {
        "services": ["mobile-banking-api", "mobile-auth", "push-notification-service", "biometric-service"],
        "alerts": ["LatencyThresholdExceeded", "HighCPUUsage", "MemoryPressure", "RateLimitExceeded"],
        "oncall_team": "mobile"
    },
    "security": {
        "services": ["fraud-detection", "aml-screening", "identity-verification", "threat-detection"],
        "alerts": ["AnomalousTransactionPattern", "SuspiciousLoginAttempt", "PotentialDataExfiltration", "UnauthorizedAccess"],
        "oncall_team": "secops"
    },
    "data": {
        "services": ["account-database", "transaction-ledger", "analytics-pipeline", "data-warehouse"],
        "alerts": ["ReplicationLagHigh", "DiskSpaceCritical", "QueryTimeout", "ConnectionPoolExhausted"],
        "oncall_team": "data"
    },
    "core": {
        "services": ["auth-service", "api-gateway", "config-service", "service-mesh"],
        "alerts": ["ServiceHealthCheckFailed", "CertificateExpiring", "HighErrorRate", "CircuitBreakerOpen"],
        "oncall_team": "platform"
    }
}


def generate_random_scenario(
    service_type: Optional[str] = None,
    severity_hint: Optional[str] = None,
    llm: Optional[ChatOpenAI] = None
) -> dict:
    """
    Generate a random but realistic incident scenario using LLM.
    
    Args:
        service_type: Optional hint for service category (payments, mobile, security, data, core)
        severity_hint: Optional hint for severity (P1, P2, P3, P4)
        llm: Optional LLM instance (creates one if not provided)
    
    Returns:
        Complete incident payload dict
    """
    if llm is None:
        llm = ChatOpenAI(model="gpt-4o", temperature=0.7)
    
    # Pick a service type if not specified
    import random
    if service_type is None or service_type not in SERVICE_TEMPLATES:
        service_type = random.choice(list(SERVICE_TEMPLATES.keys()))
    
    template = SERVICE_TEMPLATES[service_type]
    service = random.choice(template["services"])
    alert = random.choice(template["alerts"])
    
    prompt = f"""Generate a realistic banking incident payload for:
- Service: {service}
- Alert Type: {alert}
- Severity Hint: {severity_hint or 'any'}

Create a realistic incident with:
1. A specific, technical error message
2. Realistic metrics for this type of incident
3. Optionally a recent deployment that might be related

Respond with valid JSON only:
{{
    "id": "INC-2024-XXXX-XXX",
    "name": "Short descriptive name",
    "service": "{service}",
    "alert_name": "{alert}",
    "error_message": "detailed technical error message",
    "metrics": {{
        "key1": value1,
        "key2": value2
    }},
    "recent_deployments": [
        {{"service": "name", "version": "X.Y.Z", "deployed_at": "Xh ago"}}
    ]
}}"""

    response = llm.invoke([
        SystemMessage(content="You are a bank SRE generating realistic incident data. JSON only."),
        HumanMessage(content=prompt)
    ])
    
    content = response.content.strip()
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
    
    try:
        scenario = json.loads(content)
    except:
        # Fallback to a basic scenario
        scenario = {
            "id": f"INC-{datetime.now().strftime('%Y-%m%d-%H%M')}",
            "name": f"{service} Issue",
            "service": service,
            "alert_name": alert,
            "error_message": f"Error in {service}: {alert}",
            "metrics": {"error_rate": 0.3, "affected_users": 1000},
            "recent_deployments": []
        }
    
    # Add standard fields
    scenario["triggered_at"] = datetime.now().isoformat()
    scenario["oncall"] = {
        "team": template["oncall_team"],
        "engineer": f"{template['oncall_team']}-oncall@bank.com"
    }
    
    return scenario


def get_scenario(name: str) -> Optional[dict]:
    """Get a predefined scenario by name."""
    return PREDEFINED_SCENARIOS.get(name)


def list_scenarios() -> list[str]:
    """List all predefined scenario names."""
    return list(PREDEFINED_SCENARIOS.keys())


def get_scenario_display_name(name: str) -> str:
    """Get the display name for a scenario."""
    scenario = PREDEFINED_SCENARIOS.get(name, {})
    return scenario.get("name", name.replace("_", " ").title())

