// n8n Code node: "Find what moved and why" (Run once for all items)
// Input: one item per week from weekly_facts.json, plus settings from the "Settings" node.
// Output: one item per checked week with the change, ranked root causes and actions.
// Every number here is computed from the data; the AI step later only rewrites it in words.
const S = $('Settings').first().json;
const THRESHOLD = Number(S.threshold_pct ?? 25) / 100;    // flag a week when revenue moves this much
const BASE_WEEKS = Number(S.baseline_weeks ?? 4);          // compare with the average of the previous N weeks
const HOLIDAYS = (S.bank_holidays ?? '').split(',').map((d) => d.trim()).filter(Boolean);

const weeks = $input.all().map((i) => i.json).sort((a, b) => a.week.localeCompare(b.week));
const lastWeek = weeks[weeks.length - 1].week;
const target = S.mode === 'replay_all' ? null : (S.target_week || lastWeek);

const mean = (xs) => xs.reduce((a, b) => a + b, 0) / (xs.length || 1);
const gbp = (v) => (v < 0 ? '-' : '') + 'GBP ' + Math.round(Math.abs(v)).toLocaleString('en-GB');
const pct = (v) => (v >= 0 ? '+' : '') + (v * 100).toFixed(1) + '%';
const addDays = (iso, n) => { const d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };

const ACTIONS = {
  calendar: 'Expected dip from fewer trading days. Compare with the same holiday week, plan stock and staffing around bank holidays, and do not react to it as a demand problem.',
  reversal: 'An order was placed and cancelled in the same week. Exclude both from sales reporting, and add a check that holds any order far above a customer\'s normal size for review before it is booked.',
  large_order: 'One order drove the change. Confirm it is real demand, agree delivery capacity with the customer, and leave this week out of the baseline so it does not inflate next week\'s target.',
  cancellations: 'Cancellations were unusually high. Review the largest cancelled orders with the customers involved and record a reason code for each one.',
  volume_down: 'Fewer orders came in. Check whether regular customers went quiet, and contact the largest accounts that ordered in the baseline weeks but not this week.',
  volume_up: 'More orders came in. Check stock cover for the fastest-moving items so the extra demand does not turn into stockouts.',
  aov: 'Basket size changed. Check pricing, promotions and product mix for the items behind the change.',
  country: 'One market moved most of the total. Check with the main accounts and shipping for that country.',
  partial: 'The week is incomplete in the data. Wait for the full week before drawing conclusions.',
  closure: 'First week back after the shop was closed, compared with busier weeks before the break. Judge it against the same week last year instead, and do not treat it as lost demand.',
  customer: 'One account drove most of the change. Ask the account manager whether it is a one-off or a new buying pattern, and keep it out of next week\'s target.',
  new_customers: 'First-time buyers drove the change. Find where they came from (campaign, referral or marketplace) and follow up to win a second order.',
  guest: 'Guest checkouts with no customer ID drove the change, so the buyers cannot be traced. Capture an account or email at checkout so these sales can be explained next time.',
};

// A largest order cancelled in the same week (same customer, same value) is a reversal, not demand.
const reversedValue = (x) => {
  const o = x.top_order ?? {}, c = x.cancel ?? {};
  return o.customer && c.top_cancel_customer === o.customer && Math.abs(c.top_cancel_value - o.revenue) < 0.01 * o.revenue ? o.revenue : 0;
};
const clean = (x) => x.revenue - reversedValue(x);   // baseline weeks are cleaned of reversals

const out = [];
for (let i = BASE_WEEKS; i < weeks.length; i++) {
  const w = weeks[i];
  if (target && w.week !== target) continue;
  const base = weeks.slice(i - BASE_WEEKS, i);
  const net = (x) => x.revenue - (x.cancel?.cancel_value ?? 0);
  const b = {
    revenue: mean(base.map(clean)), net: mean(base.map(net)),
    orders: mean(base.map((x) => x.orders)), days: mean(base.map((x) => x.trading_days)),
    cancel: mean(base.map((x) => x.cancel?.cancel_value ?? 0)),
    topOrder: mean(base.map((x) => (reversedValue(x) ? 0 : x.top_order?.revenue ?? 0))),
  };
  b.aov = b.revenue / b.orders;
  b.newRev = mean(base.map((x) => (x.new_customer_revenue ?? 0) - (reversedValue(x) && x.top_order.customer === x.customer_swing?.customer ? reversedValue(x) : 0)));
  const aov = w.revenue / w.orders;
  const delta = w.revenue - b.revenue;
  const chg = delta / b.revenue;
  const netChg = (net(w) - b.net) / b.net;
  const holidays = HOLIDAYS.filter((d) => d >= w.week && d <= addDays(w.week, 6));
  const flagged = Math.abs(chg) >= THRESHOLD || Math.abs(netChg) >= THRESHOLD;

  const causes = [];
  // 1. Calendar: fewer trading days (bank holidays, or the last week of the file)
  const missingDays = b.days - w.trading_days;
  if (missingDays >= 0.75) {
    const partial = w.week === lastWeek;
    causes.push({
      type: partial ? 'partial' : 'calendar',
      impact: -(b.revenue / b.days) * missingDays,
      evidence: partial
        ? `Only ${w.trading_days} trading days in the file for this week (usual ${b.days.toFixed(1)}): the data ends mid-week.`
        : `${w.trading_days} trading days vs a usual ${b.days.toFixed(1)}` + (holidays.length ? `; UK bank holiday(s): ${holidays.join(', ')}` : '') + '.',
    });
  }
  // 1b. Closure: the previous week is missing because the shop did not trade
  const prevWeek = weeks[i - 1].week;
  if (addDays(prevWeek, 7) !== w.week) {
    causes.push({ type: 'closure', impact: delta,
      evidence: `No sales were recorded between ${addDays(prevWeek, 7)} and ${addDays(w.week, -1)}: this is the first week back after a closure, and the comparison weeks include the busy run-up to it.` });
  }
  // 2. One very large order (and whether it was reversed in the same week)
  const to = w.top_order ?? {};
  const c = w.cancel ?? {};
  if (to.revenue > Math.max(3 * b.topOrder, 0.1 * w.revenue)) {
    const reversed = c.top_cancel_customer === to.customer && Math.abs(c.top_cancel_value - to.revenue) < 0.01 * to.revenue;
    causes.push({
      type: reversed ? 'reversal' : 'large_order',
      impact: to.revenue - b.topOrder,
      evidence: `Order ${to.invoice} from ${to.customer ? 'customer ' + to.customer : 'a guest checkout (no customer ID)'} (${to.country}) was ${gbp(to.revenue)}, ${(100 * to.revenue / w.revenue).toFixed(0)}% of the week, vs a usual largest order of ${gbp(b.topOrder)}. Main line: ${to.top_qty.toLocaleString('en-GB')} x ${to.top_item}.`
        + (reversed ? ` It was cancelled the same week (${c.top_cancel_invoice}, ${gbp(c.top_cancel_value)}), so net sales did not change.` : ''),
    });
  }
  // 3. Cancellations well above normal (skip the part already explained by a reversal)
  const revInWeek = causes.some((x) => x.type === 'reversal') ? c.top_cancel_value : 0;
  const extraCancel = (c.cancel_value ?? 0) - revInWeek - b.cancel;
  if (extraCancel > Math.max(15000, b.cancel)) {
    causes.push({
      type: 'cancellations', impact: -extraCancel,
      evidence: `Cancellations were ${gbp(c.cancel_value)} across ${c.cancel_orders} orders vs ${gbp(b.cancel)} usually. Largest: ${c.top_cancel_invoice} for ${gbp(c.top_cancel_value)} (${c.top_cancel_item}).`,
    });
  }
  // 4. Volume vs basket size
  const dOrders = (w.orders - b.orders) * b.aov;
  const dAov = w.orders * (aov - b.aov);
  causes.push({ type: dOrders < 0 ? 'volume_down' : 'volume_up', impact: dOrders,
    evidence: `${w.orders} orders vs ${b.orders.toFixed(0)} usually (${pct(w.orders / b.orders - 1)}).` });
  causes.push({ type: 'aov', impact: dAov,
    evidence: `Average order ${gbp(aov)} vs ${gbp(b.aov)} usually (${pct(aov / b.aov - 1)}).` });
  // 5. Country that moved most
  const names = new Set([...Object.keys(w.countries), ...base.flatMap((x) => Object.keys(x.countries))]);
  const moves = [...names].map((n) => ({ n, d: (w.countries[n] ?? 0) - mean(base.map((x) => x.countries[n] ?? 0)) }))
    .sort((a, b2) => Math.abs(b2.d) - Math.abs(a.d));
  const topMove = moves[0];
  if (topMove && topMove.n !== 'United Kingdom' && Math.abs(topMove.d) > 0.3 * Math.abs(delta)) {
    causes.push({ type: 'country', impact: topMove.d,
      evidence: `${topMove.n} changed by ${gbp(topMove.d)}, ${(100 * Math.abs(topMove.d) / Math.abs(delta)).toFixed(0)}% of the total change.` });
  }

  // 6. One customer's spend against their own previous weeks
  const sw = w.customer_swing ?? {};
  const orderCauseCustomer = causes.find((x) => ['reversal', 'large_order'].includes(x.type)) ? to.customer : null;
  const reversedBefore = base.some((x) => reversedValue(x) && x.top_order.customer === sw.customer);  // their baseline was a reversed order
  if (!revInWeek && !reversedBefore && sw.customer && sw.customer !== orderCauseCustomer && Math.abs(sw.swing) > 0.25 * Math.abs(delta)) {
    causes.push({ type: 'customer', impact: sw.swing,
      evidence: `Customer ${sw.customer} spent ${gbp(sw.revenue)} vs an average of ${gbp(sw.base)} in the previous ${BASE_WEEKS} weeks.` });
  }
  // 7. First-time buyers and guest checkouts
  const dNew = (w.new_customer_revenue ?? 0) - b.newRev;
  if (!revInWeek && Math.abs(dNew) > 0.25 * Math.abs(delta)) {
    causes.push({ type: 'new_customers', impact: dNew,
      evidence: `First-time customers spent ${gbp(w.new_customer_revenue)} vs ${gbp(b.newRev)} usually.` });
  }
  const dGuest = (w.guest_revenue ?? 0) - mean(base.map((x) => x.guest_revenue ?? 0));
  if (Math.abs(dGuest) > 0.25 * Math.abs(delta)) {
    causes.push({ type: 'guest', impact: dGuest,
      evidence: `Guest checkouts (no customer ID) brought ${gbp(w.guest_revenue)} vs ${gbp(mean(base.map((x) => x.guest_revenue ?? 0)))} usually.` });
  }

  // Rank: specific causes (calendar, one order, cancellations, a country) before the general volume and basket split
  const specific = ['closure', 'calendar', 'partial', 'reversal', 'large_order', 'cancellations', 'country', 'customer', 'new_customers', 'guest'];
  const sameDir = (x) => Math.sign(x.impact) === Math.sign(delta) || ['reversal', 'cancellations', 'partial', 'closure'].includes(x.type);
  const ranked = causes.filter(sameDir).sort((a, b2) =>
    (specific.includes(b2.type) && Math.abs(b2.impact) > 0.3 * Math.abs(delta)) - (specific.includes(a.type) && Math.abs(a.impact) > 0.3 * Math.abs(delta))
    || Math.abs(b2.impact) - Math.abs(a.impact));
  const top = ranked.slice(0, 3).map((x) => ({ ...x, impact: Math.round(x.impact), share_of_change: +(Math.abs(x.impact) / Math.abs(delta)).toFixed(2), action: ACTIONS[x.type] }));
  const lead = top[0];
  const confidence = !lead ? 'low' : (lead.share_of_change >= 0.6 && specific.includes(lead.type)) ? 'high' : lead.share_of_change >= 0.4 ? 'medium' : 'low';

  out.push({ json: {
    week: w.week, flagged, revenue: Math.round(w.revenue), baseline: Math.round(b.revenue),
    change_pct: +(chg * 100).toFixed(1), net_change_pct: +(netChg * 100).toFixed(1),
    orders: w.orders, baseline_orders: Math.round(b.orders), trading_days: w.trading_days,
    bank_holidays: holidays.join(', '), root_causes: flagged ? top : [], lead_cause: flagged && lead ? lead.type : '',
    confidence: flagged ? confidence : '',
    headline: flagged
      ? `Week of ${w.week}: revenue ${pct(chg)} vs the previous ${BASE_WEEKS}-week average (${gbp(w.revenue)} vs ${gbp(b.revenue)}). Net of cancellations: ${pct(netChg)}.`
      : `Week of ${w.week}: revenue ${pct(chg)}, within the normal range. No action needed.`,
  }});
}
return out;
