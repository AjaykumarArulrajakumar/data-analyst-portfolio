// n8n Code node: "Draft summary and AI prompt" (Run once for each item)
// Writes a plain-English summary from the computed causes (works with no AI key),
// and the prompt the AI step uses to rewrite it. The AI only sees these facts.
const r = $json;
const NAMES = {
  closure: 'shop closure', calendar: 'fewer trading days (bank holiday)', partial: 'incomplete week in the data',
  reversal: 'one order placed and cancelled in the same week', large_order: 'one unusually large order',
  cancellations: 'high cancellations', volume_down: 'fewer orders', volume_up: 'more orders', aov: 'change in average order value',
  country: 'one country', customer: 'one customer', new_customers: 'first-time customers', guest: 'guest checkouts',
};
const causes = r.root_causes || [];
const lead = causes[0];
const template = [
  r.headline,
  lead ? `Most likely root cause (${r.confidence} confidence): ${NAMES[lead.type]}. ${lead.evidence}` : '',
  ...causes.slice(1).map((c, i) => `Also contributing (${i + 2}): ${NAMES[c.type]}. ${c.evidence}`),
  lead ? `Recommended action: ${lead.action}` : '',
].filter(Boolean).join('\n');

const prompt = `You are a business analyst writing a weekly revenue note for an online gift retailer's managers.
Use ONLY the facts in the JSON below. Do not add numbers, causes or events that are not in it.
If confidence is "low", say the cause is uncertain and what to check next.
Write: one sentence on what happened, one on the most likely root cause with its evidence,
one on any second cause, and one recommended action. Plain English, under 110 words, no symbols or emojis.
FACTS:
${JSON.stringify({ headline: r.headline, confidence: r.confidence, causes: causes.map((c) => ({ cause: NAMES[c.type], share_of_change: c.share_of_change, evidence: c.evidence, action: c.action })) })}`;

return { json: { ...r, summary_template: template, ai_prompt: prompt, use_ai: $('Settings').first().json.use_ai === true } };
