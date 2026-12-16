// n8n Code node: "Build weekly report and run log" (Run once for all items)
// One Markdown report covering every flagged week, plus one log row per checked week.
const items = $input.all().map((i) => i.json);
const S = $('Settings').first().json;
const flagged = items.filter((x) => x.flagged).sort((a, b) => a.week.localeCompare(b.week));
const lines = [
  `# Revenue RCA report`,
  ``,
  `Checked ${items.length} week(s); ${flagged.length} moved more than ${S.threshold_pct}% against the previous ${S.baseline_weeks}-week average.`,
  ``,
];
for (const f of flagged) {
  const text = f.ai_summary || f.summary_template;
  lines.push(`## Week of ${f.week} (${f.change_pct > 0 ? '+' : ''}${f.change_pct}%, confidence: ${f.confidence})`, '', text, '',
    `Summary written by: ${f.ai_summary ? 'AI step (' + S.ai_model + ')' : 'rule template (no AI key set)'}`, '');
}
const report = lines.join('\n');
const log = items.map((x) => ({
  week: x.week, flagged: x.flagged, revenue: x.revenue, baseline: x.baseline, change_pct: x.change_pct,
  net_change_pct: x.net_change_pct, lead_cause: x.lead_cause, confidence: x.confidence,
  causes: (x.root_causes || []).map((c) => `${c.type} (${Math.round(c.share_of_change * 100)}%)`).join('; '),
  action: x.root_causes?.[0]?.action ?? '',
}));
return [{ json: { report, log, flagged_weeks: flagged.length, checked_weeks: items.length } }];
