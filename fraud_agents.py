import os
import sys
import textwrap
import base64
import hashlib
import requests
import json
import asyncio
import httpx2 as httpx
from dotenv import load_dotenv
from mcp.client.streamable_http import streamable_http_client
from mcp import ClientSession
from google import genai

load_dotenv()

MEKO_URL = os.getenv("MEKO_ENDPOINT_URL")
MEKO_KEY = os.getenv("MEKO_API_KEY")
GEMINI_KEY = os.getenv("GEMINI_API_KEY")

gemini_client = genai.Client(api_key=GEMINI_KEY)

NO_MEMORY = "--no-memory" in sys.argv  # baseline run for comparison
REPORT = "audit_report_baseline.json" if NO_MEMORY else "audit_report.json"
HOME_LOCATION = "Noida, IN"

os.system("")  # enables colours in Windows terminals
COLOURS = {"ALLOW": "\033[92m", "FLAG": "\033[93m", "STEP_UP_AUTH": "\033[96m",
           "BLOCK": "\033[91m", "MANUAL_REVIEW": "\033[95m"}
RESET, BOLD = "\033[0m", "\033[1m"
LINE = "=" * 72

def print_header():
    print(f"\n{LINE}\n{BOLD}  REMEMBER THE ATTACKER | Multi-Agent Fraud Detection{RESET}")
    mode = "BASELINE: shared memory OFF" if NO_MEMORY else "Meko shared memory + Gemini"
    print(f"  {mode}\n{LINE}")

def print_table_head():
    print(f"\n{BOLD}{'EVENT':<9}{'USER':<11}{'TYPE':<16}{'AMOUNT':>9}  {'DECISION':<14}{'MEMORY':>6}{RESET}")
    print("-" * 72)

def print_row(e, decision, reason, hits):
    print(f"{e['event_id']:<9}{e['user_id']:<11}{e['type']:<16}{e['amount']:>9,}  "
          f"{COLOURS.get(decision, '')}{decision:<14}{RESET}{len(hits):>6}")
    if decision not in ("ALLOW", "FLAG"):
        short = textwrap.shorten(reason.replace("*", ""), width=190, placeholder=" ...")
        print(textwrap.fill(short, width=72, initial_indent="    > ", subsequent_indent="      "))

def print_summary(m):
    print(f"\n{LINE}\n{BOLD}  SUMMARY{RESET}\n{LINE}")
    for label, key in [("Events processed", "total_events"), ("Attacks caught", "caught"),
                       ("Attacks missed", "missed"), ("False positives", "false_positives"),
                       ("Manual review", "manual_review")]:
        print(f"  {label:<20}{m[key]:>6}")
    print(f"  {'Precision':<20}{m['precision']:>6.0%}\n  {'Recall':<20}{m['recall']:>6.0%}\n{LINE}")

def ask_gemini(prompt: str) -> dict:
    """Returns {"decision", "reason"}. Failures become MANUAL_REVIEW, never a fake BLOCK."""
    last_err = None
    for model_name in ["gemini-3.5-flash-lite", "gemini-3.8-flash"]:
        try:
            response = gemini_client.models.generate_content(
                model=model_name,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            data = json.loads(response.text)
            if data["decision"] in ("BLOCK", "STEP_UP_AUTH", "ALLOW"):
                use = getattr(response, "usage_metadata", None)
                return {"decision": data["decision"], "reason": data.get("reason", ""),
                        "model": model_name,
                        "input_tokens": getattr(use, "prompt_token_count", 0) or 0,
                        "output_tokens": getattr(use, "candidates_token_count", 0) or 0}
            last_err = f"invalid decision: {data['decision']}"
        except Exception as e:
            last_err = e
    return {"decision": "MANUAL_REVIEW", "reason": f"LLM unavailable: {last_err}"}

def extract_id(tool_result) -> str:
    if tool_result and tool_result.content:
        for item in tool_result.content:
            if hasattr(item, "text"):
                try:
                    data = json.loads(item.text)
                    if isinstance(data, dict):
                        return data.get("id") or data.get("conversation_id") or data.get("datapack_id") or ""
                    elif isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                        return data[0].get("id") or ""
                except Exception:
                    pass
    return ""

def find_datapack_id(node):
    """Search any response shape for the first datapack's ID."""
    if isinstance(node, dict):
        if node.get("datapack_id"):
            return node["datapack_id"]
        if node.get("id") and "name" in node:
            return node["id"]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = find_datapack_id(child)
            if found:
                return found
    return ""

async def get_datapack_id(session, conversation_id, created_reply):
    if os.getenv("MEKO_DATAPACK_ID"):
        return os.getenv("MEKO_DATAPACK_ID")
    try:  # the new conversation may already say which datapack it is in
        reply = json.loads(created_reply)
        if reply.get("datapack_id"):
            return reply["datapack_id"]
    except (ValueError, AttributeError):
        pass
    text = await call(session, "datapack_list", {"conversation_id": conversation_id})
    try:
        found = find_datapack_id(json.loads(text))
    except ValueError:
        found = ""
    if not found:
        raise SystemExit(f"Datapack ID not found. Meko replied:\n{text[:800]}")
    return found

async def call(session, tool, args):
    """Call a Meko tool and print a warning if it reports an error."""
    result = await session.call_tool(tool, arguments=args)
    text = " ".join(getattr(i, "text", "") for i in (result.content if result else []))
    if getattr(result, "is_error", False) or text.startswith('{"error"'):
        print(f"  [Meko warning] {tool}: {text[:300]}")
    return text

async def search_playbook(session, base, query):
    text = await call(session, "knowledgebase_search",
                      {**base, "query": query, "limit": 3, "agent_id": "transaction_risk_agent"})
    return text[:2500] if "PB-" in text else ""

async def upload_playbook(session, base):
    with open("playbook.md", "rb") as f:
        data = f.read()
    text = await call(session, "knowledgebase_upload_document", {
        **base, "filename": "playbook.md", "size": len(data),
        "content_hash": hashlib.sha256(data).hexdigest(),
        "content_head_base64": base64.b64encode(data[:3072]).decode()})
    try:
        info = json.loads(text)
        if info.get("url"):
            requests.post(info["url"], data=info["fields"],
                          files={"file": ("playbook.md", data)}, timeout=60).raise_for_status()
    except Exception as e:
        print(f"  [Playbook upload failed] {e}")
        return
    for _ in range(12):  # indexing takes a while
        if await search_playbook(session, base, "account takeover playbook"):
            print("  Fraud playbook ready in Meko knowledgebase")
            return
        await asyncio.sleep(10)
    print("  [Warning] playbook not searchable yet; continuing without it")

async def remember(session, base, agent, text):
    if NO_MEMORY:
        return
    await session.call_tool("memory_add", arguments={**base, "agent_id": agent, "text": text})

async def recall(session, base, query, must_have):
    """Search Meko and keep only rows containing every string in must_have."""
    if NO_MEMORY:
        return []
    args = {**base, "agent_id": "transaction_risk_agent", "query": query,
            "run_id": base["conversation_id"]}
    result = await session.call_tool("memory_search", arguments=args)
    hits = []
    for item in (result.content if result else []):
        try:
            parsed = json.loads(item.text)
            rows = parsed.get("results", parsed.get("memories", []))
        except Exception:
            continue
        for row in rows:
            text = json.dumps(row)
            if "DECISION_TRACE" not in text and all(m in text for m in must_have):
                hits.append(text)
    return hits

async def login_agent(session, base, e):
    if e["location"] == HOME_LOCATION and e["status"] == "success":
        return "ALLOW", "Normal login", []
    signal = (f"RISK_SIGNAL_VERIFIED | User: {e['user_id']} | Type: {e['type']} | "
              f"Location: {e['location']} | Device: {e['device']} | "
              f"Status: {e['status']} | Event: {e['event_id']}")
    await remember(session, base, "login_security_agent", signal)
    return "FLAG", signal, []

async def transaction_agent(session, base, e):
    uid, dev = e["user_id"], e["device"]
    # 1. this user's own warning signals
    hits = await recall(session, base, f"RISK_SIGNAL_VERIFIED User: {uid}",
                        ["RISK_SIGNAL_VERIFIED", f"User: {uid} |"])
    # 2. fraud already confirmed on this device, for ANY user
    hits += await recall(session, base, f"CONFIRMED_FRAUD_PATTERN Device: {dev}",
                         ["CONFIRMED_FRAUD_PATTERN", f"Device: {dev} |"])

    risky = (hits or e["amount"] > 50000 or e["location"] != HOME_LOCATION
             or e["status"] == "test_card")
    if not risky:
        return "ALLOW", "No risk signals", hits

    clean = {k: v for k, v in e.items() if k != "is_attack"}
    playbook = await search_playbook(
        session, base, f"rule for {e['status']} payment of {e['amount']} in {e['location']}")
    result = ask_gemini(f"""You are a financial fraud risk agent.
Transaction: {json.dumps(clean)}
Shared memory from Meko: {hits}
Playbook from Meko knowledgebase: {playbook}
A large amount or a new city alone is not proof of fraud.
Reply as JSON: {{"decision": "BLOCK" | "STEP_UP_AUTH" | "ALLOW",
"reason": "two sentences citing the signals used"}}""")

    if "model" in result:
        await call(session, "track_token_usage", {
            **base, "name": "LLM Response", "model": result["model"],
            "input_tokens": result["input_tokens"], "output_tokens": result["output_tokens"]})

    # Policy rule: a device with confirmed fraud on another account is never allowed
    other_user_fraud = any("CONFIRMED_FRAUD_PATTERN" in h and f"User: {uid} |" not in h
                           for h in hits)
    if other_user_fraud and result["decision"] != "BLOCK":
        result = {"decision": "BLOCK",
                  "reason": f"Policy rule: device {dev} has confirmed fraud on another account. "
                            f"LLM had said {result['decision']}: {result['reason']}"}

    if result["decision"] == "BLOCK":
        await remember(session, base, "transaction_risk_agent",
                       f"CONFIRMED_FRAUD_PATTERN | User: {uid} | Device: {dev} | "
                       f"Event: {e['event_id']} | {result['reason']}")
    return result["decision"], result["reason"], hits

def score(traces):
    flagged = [t["decision"] != "ALLOW" for t in traces]
    actual = [t["is_attack"] for t in traces]
    tp = sum(f and a for f, a in zip(flagged, actual))
    fp = sum(f and not a for f, a in zip(flagged, actual))
    fn = sum(a and not f for f, a in zip(flagged, actual))
    return {"total_events": len(traces), "caught": tp, "missed": fn, "false_positives": fp,
            "precision": round(tp / (tp + fp), 2) if tp + fp else 0,
            "recall": round(tp / (tp + fn), 2) if tp + fn else 0,
            "manual_review": sum(t["decision"] == "MANUAL_REVIEW" for t in traces)}

async def process(session, base, events):
    traces = []
    print_table_head()
    for e in events:
        agent = transaction_agent if e["type"] == "transaction" else login_agent
        decision, reason, hits = await agent(session, base, e)
        trace = {"event_id": e["event_id"], "user_id": e["user_id"],
                 "agent": agent.__name__, "decision": decision, "reason": reason,
                 "meko_memory_used": bool(hits), "memory_hits": len(hits)}
        if decision != "ALLOW":
            seen = {k: v for k, v in e.items() if k != "is_attack"}
            await call(session, "conversation_add_message", {
                **base, "agent_id": "fraud_orchestrator", "input": json.dumps(seen),
                "output": decision, "reasoning": reason, "metadata": json.dumps(trace)})
        print_row(e, decision, reason, hits)
        traces.append({**trace, "is_attack": e["is_attack"]})
    return traces

async def run_fraud_detection_pipeline():
    print_header()
    with open("events_stream.json") as f:
        events = json.load(f)
    headers = {"Authorization": f"Bearer {MEKO_KEY}", "X-API-Key": MEKO_KEY}
    async with httpx.AsyncClient(headers=headers, timeout=60.0) as http_client:
        async with streamable_http_client(MEKO_URL, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                created = await call(session, "conversation_create", {
                    "title": "Fraud Detection Audit Trace", "agent_id": "fraud_orchestrator"})
                try:
                    reply = json.loads(created)
                    conv_id = reply.get("conversation_id") or reply.get("id")
                except (ValueError, AttributeError):
                    conv_id = None
                if not conv_id:
                    raise SystemExit(f"Conversation not created. Meko replied:\n{created[:800]}")
                datapack_id = await get_datapack_id(session, conv_id, created)
                print(f"  Connected to Meko | datapack {datapack_id[:8]}")
                base = {"conversation_id": conv_id, "datapack_id": datapack_id}
                await upload_playbook(session, base)
                traces = await process(session, base, events)
                report = {"metrics": score(traces), "decision_traces": traces}
                content = json.dumps(report, indent=4).encode()
                await call(session, "artifact_put", {
                    **base, "filename": REPORT, "content_type": "application/json",
                    "content_base64": base64.b64encode(content).decode(),
                    "agent_id": "fraud_orchestrator"})

    with open(REPORT, "w") as f:
        json.dump(report, f, indent=4)
    print_summary(report["metrics"])
    print(f"  Saved: {REPORT} (local copy)")

if __name__ == "__main__":
    asyncio.run(run_fraud_detection_pipeline())