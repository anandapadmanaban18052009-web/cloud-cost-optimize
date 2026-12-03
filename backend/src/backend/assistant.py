"""AI Cost Assistant: Plain-English explanations grounded in live telemetry & ML state."""

from __future__ import annotations

from typing import Any

from .ml_engine import CloudGuardianEngine


def answer_cost_question(engine: CloudGuardianEngine, question: str) -> dict[str, Any]:
    """Answer user questions about cloud costs, anomalies, idle servers, and recommendations."""
    q = question.strip().lower()
    overview = engine.get_overview()
    savings = overview["savings"]
    kpis = overview["kpis"]
    recs = engine.recommendations
    servers = engine.server_summaries
    anomalies = engine.anomalies
    demand = engine.demand_periods

    # Check if user asked about a specific server by name
    mentioned_server = next((s for s in servers if s["name"].lower() in q or s["server_id"].lower() in q), None)
    if mentioned_server:
        matching_rec = next((r for r in recs if r["server_id"] == mentioned_server["server_id"]), None)
        answer = (
            f"**{mentioned_server['name']}** (`{mentioned_server['instance_type']}`, {mentioned_server['environment']}) "
            f"currently costs **${mentioned_server['effective_monthly_cost']:.2f}/mo** in simulated billing.\n\n"
            f"- **Utilization:** Average CPU **{mentioned_server['avg_cpu']}%** (p95: {mentioned_server['p95_cpu']}%), "
            f"Average RAM **{mentioned_server['avg_ram']}%** (p95: {mentioned_server['p95_ram']}%).\n"
            f"- **ML 24h Forecast:** Predicted peak CPU **{mentioned_server['predicted_peak_cpu_24h']}%**, "
            f"predicted peak RAM **{mentioned_server['predicted_peak_ram_24h']}%**.\n"
            f"- **Health Status:** `{mentioned_server['status'].replace('_', ' ').upper()}`."
        )
        if matching_rec:
            impact = (
                f"saves **${matching_rec['monthly_savings']:.2f}/mo** (${matching_rec['annual_savings']:.2f}/yr)"
                if matching_rec["monthly_savings"] >= 0
                else f"adds **${abs(matching_rec['monthly_savings']):.2f}/mo** to prevent an SLA capacity shortage"
            )
            answer += (
                f"\n\n**Recommended Action ({matching_rec['rec_id']}):** {matching_rec['title']} — this {impact}. "
                f"Reason: {matching_rec['why_explanation']}"
            )
        return {
            "answer": answer,
            "highlights": [
                f"Status: {mentioned_server['status']}",
                f"Monthly Cost: ${mentioned_server['effective_monthly_cost']:.2f}",
                f"ML Peak CPU: {mentioned_server['predicted_peak_cpu_24h']}%",
            ],
            "suggested_followups": [
                "Why are my cloud costs high this month?",
                "Which servers are idle right now?",
                "How much can I save per year?",
            ],
        }

    # Cost spike / anomaly question
    if any(word in q for word in ["spike", "anomaly", "unusual", "increase", "jump", "high", "expensive", "why"]):
        top_env = overview["cost_by_environment"][0]
        top_svc = overview["cost_by_service"][0]
        if anomalies:
            latest_anom = anomalies[-1]
            anom_text = (
                f"Our IsolationForest + Z-score detector flagged **{len(anomalies)} unusual spend spike(s)**, "
                f"most recently on **{latest_anom['date']}** (**${latest_anom['actual_cost']:.2f}** vs expected "
                f"**${latest_anom['expected_cost']:.2f}**, +{latest_anom['spike_pct']}%): *{latest_anom['root_cause']}*."
            )
        else:
            anom_text = "No abnormal daily spend spikes are active right now."

        answer = (
            f"Your estimated monthly cloud run-rate is **${kpis['estimated_monthly_spend']:.2f}/mo** "
            f"(${savings['current_annual_runrate']:.2f}/yr) across **{kpis['total_servers']} simulated servers**.\n\n"
            f"1. **Biggest Cost Drivers:** `{top_env['name']}` accounts for **{top_env['share_pct']}%** "
            f"(${top_env['monthly_cost']:.2f}/mo) and `{top_svc['name']}` is the top service at **{top_svc['share_pct']}%**.\n"
            f"2. **Idle & Underutilized Waste:** You currently have **{kpis['idle_servers']} idle** and "
            f"**{kpis['underutilized_servers']} underutilized** servers costing money 24/7.\n"
            f"3. **Anomaly Check:** {anom_text}"
        )
        return {
            "answer": answer,
            "highlights": [
                f"Monthly Run-Rate: ${kpis['estimated_monthly_spend']:.2f}",
                f"Top Env: {top_env['name']} ({top_env['share_pct']}%)",
                f"Anomalies Flagged: {len(anomalies)}",
            ],
            "suggested_followups": [
                "How much can I save per year?",
                "Which servers are idle right now?",
                "Tell me about prod-auth-cluster",
            ],
        }

    # Idle or underutilized servers
    if any(word in q for word in ["idle", "unused", "waste", "zombie", "underutilized"]):
        idle_list = [s for s in servers if s["status"] == "idle"]
        under_list = [s for s in servers if s["status"] == "underutilized"]
        lines = []
        for s in idle_list:
            lines.append(
                f"- **{s['name']}** (`{s['instance_type']}`, {s['environment']}): {s['avg_cpu']}% avg CPU, "
                f"{s['idle_time_pct']}% idle time — **${s['effective_monthly_cost']:.2f}/mo**"
            )
        for s in under_list:
            lines.append(
                f"- **{s['name']}** (`{s['instance_type']}`, {s['environment']}): underutilized at {s['p95_cpu']}% p95 CPU — "
                f"**${s['effective_monthly_cost']:.2f}/mo**"
            )
        answer = (
            f"I found **{len(idle_list)} idle servers** and **{len(under_list)} underutilized servers** in the simulated fleet:\n\n"
            + "\n".join(lines)
            + f"\n\nApproving the pending rightsizing & hibernation recommendations would save **${savings['gross_waste_monthly']:.2f}/mo** in gross waste."
        )
        return {
            "answer": answer,
            "highlights": [
                f"Idle Servers: {len(idle_list)}",
                f"Underutilized: {len(under_list)}",
                f"Gross Waste: ${savings['gross_waste_monthly']:.2f}/mo",
            ],
            "suggested_followups": [
                "How does administrator approval work?",
                "When are high and low demand periods?",
                "Tell me about legacy-batch-exporter",
            ],
        }

    # Savings / recommendations / optimization
    if any(word in q for word in ["save", "saving", "recommend", "optimi", "reduce", "cut"]):
        top_recs = [r for r in recs if r["monthly_savings"] > 0][:3]
        bullets = "\n".join(
            f"- **{r['rec_id']} ({r['server_name']}):** Save **${r['monthly_savings']:.2f}/mo** (${r['annual_savings']:.2f}/yr) — {r['title']}"
            for r in top_recs
        )
        answer = (
            f"You can reduce cloud expenses by **${savings['total_estimated_monthly_savings']:.2f}/mo** "
            f"(**${savings['total_estimated_annual_savings']:.2f}/yr**, ~**{savings['optimization_potential_pct']}%** net reduction) "
            f"while protecting application SLAs.\n\n"
            f"**Top Savings Opportunities:**\n{bullets}\n\n"
            f"**Already Approved:** ${savings['approved_monthly_savings']:.2f}/mo | "
            f"**Pending Admin Approval:** ${savings['pending_monthly_savings']:.2f}/mo."
        )
        return {
            "answer": answer,
            "highlights": [
                f"Net Monthly Savings: ${savings['total_estimated_monthly_savings']:.2f}",
                f"Net Annual Savings: ${savings['total_estimated_annual_savings']:.2f}",
                f"Pending Approval: {kpis['pending_recommendations']}",
            ],
            "suggested_followups": [
                "Will rightsizing hurt application performance?",
                "When are high and low demand periods?",
                "What happens if traffic spikes?",
            ],
        }

    # Demand prediction / schedule / performance / capacity
    if any(word in q for word in ["predict", "demand", "peak", "low", "scale", "performance", "sla", "capacity"]):
        cap_risk = [s for s in servers if s["status"] == "capacity_risk"]
        cap_note = (
            f"However, **{cap_risk[0]['name']}** is flagged for a predicted capacity shortage "
            f"(forecast peak **{cap_risk[0]['predicted_peak_cpu_24h']}% CPU**) — we recommend scaling it up before peak traffic."
            if cap_risk
            else "All production servers stay within healthy capacity thresholds."
        )
        answer = (
            f"Our Scikit-learn `RandomForestRegressor` models predict the next 24 hours of CPU & RAM demand per server:\n\n"
            f"- **Peak High-Demand Window:** `{demand['peak_window_summary']}` (peak fleet average **{demand['peak_fleet_cpu']}% CPU** at {demand['peak_hour']}).\n"
            f"- **Low-Demand Off-Peak Window:** `{demand['low_window_summary']}` (trough **{demand['trough_fleet_cpu']}% CPU** at {demand['trough_hour']}).\n"
            f"- **Scaling & SLA Protection:** Rightsizing targets <= 72% peak CPU headroom so performance isn't degraded. {cap_note}"
        )
        return {
            "answer": answer,
            "highlights": [
                f"Peak Window: {demand['peak_window_summary']}",
                f"Low Window: {demand['low_window_summary']}",
                f"Scale-down hrs/day: {demand['recommended_scale_down_hours']}h",
            ],
            "suggested_followups": [
                "Tell me about prod-auth-cluster",
                "How much can I save per year?",
                "How does administrator approval work?",
            ],
        }

    # Governance / Admin approval / Simulated vs Real AWS
    if any(word in q for word in ["admin", "approv", "real", "aws", "simulat", "safe"]):
        answer = (
            "**Safety & Governance Controls:**\n\n"
            "1. **Simulated Mode Clearly Separated:** All telemetry and billing figures currently come from our local Pandas simulator (`SIMULATED` badge) — zero live AWS charges occur.\n"
            "2. **Mandatory Administrator Approval:** No optimization (downsize, hibernate, or scale-up) is ever applied automatically. "
            "An administrator must review the before/after comparison, check the safety confirmation, and sign off with their name and audit note.\n"
            "3. **Future AWS Integration:** Connecting AWS CloudWatch and AWS Cost Explorer requires read-only IAM role credentials first, with write actions strictly gated by admin sign-off."
        )
        return {
            "answer": answer,
            "highlights": [
                "Mode: Simulated Sandbox",
                "Real Cloud Changes: Admin Approval Locked",
                "Audit Trail: Enabled",
            ],
            "suggested_followups": [
                "Why are my cloud costs high this month?",
                "How much can I save per year?",
                "Which servers are idle right now?",
            ],
        }

    # Default helpful summary
    answer = (
        f"Here is your **Smart Cloud Cost Guardian** snapshot (Simulated Mode):\n\n"
        f"- **Monthly Cloud Spend:** **${kpis['estimated_monthly_spend']:.2f}/mo** across {kpis['total_servers']} servers.\n"
        f"- **Estimated Net Savings:** **${savings['total_estimated_monthly_savings']:.2f}/mo** (**${savings['total_estimated_annual_savings']:.2f}/yr**).\n"
        f"- **Attention Needed:** {kpis['idle_servers']} idle servers, {kpis['underutilized_servers']} underutilized servers, "
        f"{kpis['capacity_risk_servers']} capacity risk alert, and {len(anomalies)} detected cost anomalies.\n\n"
        "Ask me about specific servers (like `prod-auth-cluster` or `legacy-batch-exporter`), cost spikes, peak hours, or how to approve recommendations!"
    )
    return {
        "answer": answer,
        "highlights": [
            f"Monthly Spend: ${kpis['estimated_monthly_spend']:.2f}",
            f"Annual Savings: ${savings['total_estimated_annual_savings']:.2f}",
            f"Alerts: {kpis['active_alerts']}",
        ],
        "suggested_followups": [
            "Why are my cloud costs high this month?",
            "Which servers are idle right now?",
            "When are high and low demand periods?",
            "How much can I save per year?",
        ],
    }
