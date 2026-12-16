"""Assemble the importable n8n workflow from the Code-node files in this folder."""
import json, uuid
js = lambda f: open(f).read()
HOL = "2010-12-27,2010-12-28,2011-01-03,2011-04-22,2011-04-25,2011-04-29,2011-05-02,2011-05-30,2011-08-29,2011-12-26,2011-12-27"
def node(name, typ, ver, pos, params, **extra):
    return {"parameters": params, "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, name)), "name": name,
            "type": typ, "typeVersion": ver, "position": pos, **extra}
def a(name, value, typ):
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, name)), "name": name, "value": value, "type": typ}
nodes = [
 node("Run now", "n8n-nodes-base.manualTrigger", 1, [0, 200], {}),
 node("Every Monday 08:00", "n8n-nodes-base.scheduleTrigger", 1.2, [0, 400],
      {"rule": {"interval": [{"field": "weeks", "triggerAtDay": [1], "triggerAtHour": 8}]}}),
 node("Settings", "n8n-nodes-base.set", 3.4, [220, 300], {"mode": "manual", "includeOtherFields": False, "options": {},
      "assignments": {"assignments": [
        a("mode", "replay_all", "string"), a("target_week", "", "string"),
        a("threshold_pct", 25, "number"), a("baseline_weeks", 4, "number"),
        a("bank_holidays", HOL, "string"),
        a("data_file", "={{ $env.RCA_DIR }}/data/weekly_facts.json", "string"),
        a("report_dir", "={{ $env.RCA_DIR }}/results", "string"),
        a("use_ai", False, "boolean"), a("ai_model", "gemini-2.5-flash", "string")]}}),
 node("Read weekly facts", "n8n-nodes-base.readWriteFile", 1, [440, 300], {"operation": "read", "fileSelector": "={{ $json.data_file }}", "options": {}}),
 node("Parse JSON", "n8n-nodes-base.extractFromFile", 1, [660, 300], {"operation": "fromJson", "options": {}}),
 node("One item per week", "n8n-nodes-base.splitOut", 1, [880, 300], {"fieldToSplitOut": "data", "options": {}}),
 node("Find what moved and why", "n8n-nodes-base.code", 2, [1100, 300], {"jsCode": js("rca_engine.js")}),
 node("Draft summary and AI prompt", "n8n-nodes-base.code", 2, [1320, 300], {"mode": "runOnceForEachItem", "jsCode": js("write_summary.js")}),
 node("Flagged and AI on?", "n8n-nodes-base.if", 2.2, [1540, 300], {"options": {}, "conditions": {
      "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2}, "combinator": "and",
      "conditions": [
        {"id": "c1", "leftValue": "={{ $json.flagged }}", "rightValue": "", "operator": {"type": "boolean", "operation": "true", "singleValue": True}},
        {"id": "c2", "leftValue": "={{ $json.use_ai }}", "rightValue": "", "operator": {"type": "boolean", "operation": "true", "singleValue": True}}]}}),
 node("Ask Gemini to write the note", "n8n-nodes-base.httpRequest", 4.2, [1760, 200], {
      "method": "POST",
      "url": "=https://generativelanguage.googleapis.com/v1beta/models/{{ $('Settings').first().json.ai_model }}:generateContent",
      "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
      "sendBody": True, "specifyBody": "json",
      "jsonBody": "={{ JSON.stringify({ contents: [{ parts: [{ text: $json.ai_prompt }] }], generationConfig: { temperature: 0.2 } }) }}",
      "options": {"timeout": 30000}}, onError="continueRegularOutput", notes="Credential: Header Auth, name x-goog-api-key, value = your Gemini API key."),
 node("Keep AI text (or fall back)", "n8n-nodes-base.code", 2, [1980, 200], {"mode": "runOnceForEachItem", "jsCode":
      "// If the AI call failed or returned nothing, keep the rule template so the report never goes out empty.\n"
      "const src = $('Draft summary and AI prompt').item.json;\n"
      "const text = $json.candidates?.[0]?.content?.parts?.[0]?.text?.trim();\n"
      "return { json: { ...src, ai_summary: text || '', ai_error: text ? '' : ($json.error?.message || 'no text returned') } };\n"}),
 node("Merge AI and rule summaries", "n8n-nodes-base.merge", 3, [2200, 300], {}),
 node("Build weekly report and run log", "n8n-nodes-base.code", 2, [2420, 300], {"jsCode": js("format_report.js")}),
 node("Report to Markdown file", "n8n-nodes-base.convertToFile", 1.1, [2640, 200], {"operation": "toText", "sourceProperty": "report",
      "options": {"fileName": "rca_report.md"}}),
 node("Save report", "n8n-nodes-base.readWriteFile", 1, [2860, 200], {"operation": "write",
      "fileName": "={{ $('Settings').first().json.report_dir }}/rca_report.md", "options": {}}),
 node("One row per week", "n8n-nodes-base.splitOut", 1, [2640, 420], {"fieldToSplitOut": "log", "options": {}}),
 node("Log to CSV", "n8n-nodes-base.convertToFile", 1.1, [2860, 420], {"options": {"fileName": "rca_run_log.csv"}}),
 node("Save run log", "n8n-nodes-base.readWriteFile", 1, [3080, 420], {"operation": "write",
      "fileName": "={{ $('Settings').first().json.report_dir }}/rca_run_log.csv", "options": {}}),
 node("Email the report (connect Gmail)", "n8n-nodes-base.gmail", 2.1, [3080, 200], {"sendTo": "you@example.com",
      "subject": "=Weekly revenue RCA: {{ $('Build weekly report and run log').first().json.flagged_weeks }} week(s) flagged",
      "emailType": "text", "message": "={{ $('Build weekly report and run log').first().json.report }}", "options": {}}, disabled=True),
]
C = lambda *targets: {"main": [[{"node": t, "type": "main", "index": i} for t, i in group] for group in targets]}
connections = {
 "Run now": C([("Settings", 0)]), "Every Monday 08:00": C([("Settings", 0)]),
 "Settings": C([("Read weekly facts", 0)]), "Read weekly facts": C([("Parse JSON", 0)]),
 "Parse JSON": C([("One item per week", 0)]), "One item per week": C([("Find what moved and why", 0)]),
 "Find what moved and why": C([("Draft summary and AI prompt", 0)]),
 "Draft summary and AI prompt": C([("Flagged and AI on?", 0)]),
 "Flagged and AI on?": C([("Ask Gemini to write the note", 0)], [("Merge AI and rule summaries", 1)]),
 "Ask Gemini to write the note": C([("Keep AI text (or fall back)", 0)]),
 "Keep AI text (or fall back)": C([("Merge AI and rule summaries", 0)]),
 "Merge AI and rule summaries": C([("Build weekly report and run log", 0)]),
 "Build weekly report and run log": C([("Report to Markdown file", 0), ("One row per week", 0)]),
 "Report to Markdown file": C([("Save report", 0)]),
 "Save report": C([("Email the report (connect Gmail)", 0)]),
 "One row per week": C([("Log to CSV", 0)]), "Log to CSV": C([("Save run log", 0)]),
}
wf = {"name": "AI RCA assistant - weekly revenue root cause", "nodes": nodes, "connections": connections,
      "settings": {"executionOrder": "v1"}, "pinData": {}, "active": False}
json.dump(wf, open("rca_assistant_workflow.json", "w"), indent=2)
print(len(nodes), "nodes")
