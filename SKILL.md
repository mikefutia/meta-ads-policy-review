---
name: ad-preflight
description: >
  Pre-flight policy check for Meta ads. Drop in ad copy (one ad or a batch) and it
  fetches Meta's live Advertising Standards, checks every element of every ad against
  the actual policy text, and returns a verdict per ad — Cleared for launch / Fix
  before launch / Grounded — with the exact violating phrase, the policy citation,
  and a rewrite that keeps the selling intent. Trigger on "run ad preflight",
  "preflight my ads", "will this ad get rejected", "check my ad against Meta policies",
  "policy check this ad", "why did Meta reject my ad".
allowed-tools: Bash(python3 *) Read Write
---

# Ad Preflight

**The problem this solves:** Meta rejects ads for policy reasons every day, and almost every rejection was preventable — a phrase that calls out a personal attribute, a health claim worded one notch too hard, an income promise, a before/after implication. The cost isn't just the bounced ad: repeated disapprovals train Meta's system to distrust the account, throttle delivery, and eventually restrict it. By the time you're appealing a restriction, it's weeks of lost spend.

This skill is the check that happens *before* Meta sees the ad. It reads your ad copy, works out which of Meta's Advertising Standards apply, pulls the **live policy text** from Meta's Transparency Center (never a stale hardcoded rule list — Meta edits these pages), and grades every element of every ad against what the policy actually says. Verdicts come back per ad:

- ✅ **Cleared for launch** — no findings worth acting on.
- ⚠️ **Fix before launch** — likely flag; specific fixes provided.
- ⛔ **Grounded** — clear violation; do not submit until rewritten.

Policy pages are fetched with **your own web tools** (Meta's Transparency Center is JS-rendered, so raw HTTP fetches return an empty shell — never try that route). The one script is Python 3 **stdlib only** — no pip installs, no API keys, no Meta login. Output goes to `./preflight-run/` in the current folder.

**Portability:** `${CLAUDE_SKILL_DIR}` means this skill's own folder — if the variable isn't set in your environment (e.g. claude.ai), use the path to the folder containing this SKILL.md. If you can't open a browser at the end, run the renderer with `--no-open` and give the user `dashboard.html` as a downloadable file. If the session has no web access at all, stop and tell the user — a policy check graded from memory instead of live policy text is not worth shipping.

## 0 — Intake: the ads

Look in the current folder for ad copy (a text/markdown/CSV file of ads). If found, confirm it with the user; if not, ask them to paste their ad(s) directly into chat. One ad or twenty — the pipeline is the same. For each ad, capture whatever elements exist:

- **Headline**
- **Primary text** (body)
- **Description** (if any)
- **CTA button text**
- **Visual description** (optional — one sentence on what the image/video shows; text-in-image and before/after imagery are policy-relevant)
- **Landing page URL** (optional — enables the claim cross-check in step 4)

Also ask two context questions (don't skip these — they change which policies apply):

1. **What's the product and offer?** (1–2 sentences)
2. **Special Ad Category?** — None / Employment / Credit / Housing / Social issues & politics. If the user doesn't know, it's almost always **None** for DTC; note the assumption.

Save the structured intake to `./preflight-run/ads.json` (one entry per ad, with an `id` like `ad-1`, a short human `label`, and the elements above).

## 1 — Decide which policies apply

Reason about the ads **before** fetching anything. A typical DTC ad needs 4–7 policy pages, not the whole standards library. Build the list in three layers:

**Baseline — check for every ad, always:**
- Privacy Violations and Personal Attributes
- Fraud, Scams and Deceptive Practices
- Unacceptable Business Practices
- Spam
- Profanity

**Content-triggered — add when the ad touches the topic:**

| The ad mentions or implies… | Add |
|---|---|
| Health, supplements, weight, skin, sleep, energy, gut, "fixes/cures/treats" | Health and Wellness |
| Weight loss, body transformation, before/after (in copy OR visual) | Health and Wellness + Suicide, Self-Injury, and Eating Disorders |
| Income, earnings, "make $X", financial freedom, side hustle | Financial and Insurance Products and Services (plus the deceptive-practices baseline, weighted up) |
| Alcohol, CBD, drugs, gambling, dating, adult themes, weapons | the matching Restricted Goods and Services page |
| Crypto, investment products | Cryptocurrency Products and Services / Financial and Insurance Products and Services |
| "You" + a condition/attribute ("your acne", "moms over 40", "struggling with…") | Privacy Violations and Personal Attributes (weight it heavily) |
| Contests, "tag a friend", "comment below", clickbait mechanics | Spam |
| Newsjacking a crisis, disaster, or controversy | Commercial Exploitation of Crises and Controversial Events |

**Category-triggered:** if the user declared a Special Ad Category, add the matching page (Discriminatory Practices for Employment/Credit/Housing; Ads about Social Issues, Elections or Politics for SIEP).

## 2 — Fetch the live policy text (with your web tools)

Meta's Transparency Center is JS-rendered — **use your web fetch/search tools, never a raw HTTP fetch.** If a scraping tool that renders JS (Firecrawl or similar MCP) is connected in the session, prefer it: it returns the full policy text including the ✅/❌ example lists, which are the best citation material. A built-in web fetch works fine otherwise — no extra tools required.

1. Read `${CLAUDE_SKILL_DIR}/policy-map.json` — a dated snapshot of policy titles → canonical URLs.
2. Fetch the live index (`https://transparency.meta.com/policies/ad-standards/`) and verify the pages you need still exist under those titles/URLs. If the map has drifted (renamed or moved page), use the live index's URL and note the drift in `caveats`.
3. Fetch each needed policy page and save the substantive policy text — the restriction clauses, definitions, and listed examples, quoted faithfully — to `./preflight-run/policies/<slug>.txt` with the source URL on the first line. These files are the citation source for step 3 and the user's audit trail.

Fetch each policy page **once per session**, even when checking 20 ads. If a page won't come back through any web tool, drop that policy from the run and say so in `caveats` — never grade against a policy from memory.

## 3 — The check (this is your job, not a script's)

Read every fetched policy file fully. Then, for **each ad × each applicable policy**, walk every element (headline, primary text, description, CTA, visual description) and ask:

1. Does any phrase, implication, or pattern match something this policy restricts?
2. **Quote the policy.** Pull the exact clause from the fetched text. A finding you can't cite is not a finding — drop it.
3. Grade the severity:

| Severity | Meaning |
|---|---|
| **grounded** | Direct match to a "not allowed" clause. Meta will almost certainly reject it. |
| **fix** | Likely flag — risky wording, implication, or pattern Meta's review commonly catches. |
| **watch** | Edge case. Enforcement varies; worth knowing, not always worth changing. |

**Calibration notes — where DTC ads actually die:**
- **Personal attributes is the #1 killer.** The violation is *addressing the reader's attribute*, not mentioning the topic. "Struggling with acne?" → grounded. "Formulated for stubborn breakouts" → typically fine. The test: does the ad assert or imply something about *the person reading it*?
- **Implication counts.** "Melt stubborn fat" implies a weight-loss outcome even without a number. Meta reads implications; so should you.
- **Both directions have a cost.** Over-flagging teaches the user to ignore the tool; under-flagging gets accounts restricted. When a finding is genuinely borderline, grade it `watch` and say why — never inflate severity to look thorough.

**For every finding, write a rewrite that preserves the selling intent.** A rewrite that waters the ad down to nothing is a different ad, not a fix. Change *how* the claim is expressed (outcome → mechanism, "you" → the product, promise → possibility), not *what's being sold*. If an ad has any `grounded` or `fix` findings, also compose one **full safe rewrite** of the complete ad (headline + primary text + CTA) that would clear the check.

## 4 — Optional: landing page cross-check

If a landing page URL was provided, fetch it with your web tools (save the text to `./preflight-run/landing-pages/<slug>.txt`) and check: does the LP make claims that would be flagged if they were in the ad? (Meta reviews the destination too — a clean ad pointing at a "lose 20 lbs in 30 days" page still gets rejected.) Does the page load at all? Add findings with `element: "landing_page"`.

## 5 — Write `./preflight-run/findings.json`

In EXACTLY this schema:

```json
{
  "brand": "Brand Name",
  "generated_on": "YYYY-MM-DD",
  "product_context": "what's being sold, echoed back",
  "special_ad_category": "None",
  "policies_checked": [{"title": "Personal Attributes", "url": "https://..."}],
  "ads": [{
    "id": "ad-1",
    "label": "short human label",
    "elements": {"headline": "...", "primary_text": "...", "description": "", "cta": "", "visual": "", "landing_page": ""},
    "verdict": "cleared|fix|grounded",
    "findings": [{
      "issue": "the exact phrase or pattern, quoted verbatim from the ad",
      "element": "headline|primary_text|description|cta|visual|landing_page",
      "policy": "policy title",
      "policy_url": "https://...",
      "citation": "direct quote from the fetched policy text",
      "severity": "grounded|fix|watch",
      "why": "one or two sentences grounding the call in the citation",
      "rewrite": "safer wording that keeps the selling intent"
    }],
    "safe_rewrite": {"headline": "...", "primary_text": "...", "cta": "..."}
  }],
  "caveats": ["honest limits of this run"]
}
```

- Ad verdict = worst finding: any `grounded` → **grounded**; else any `fix` → **fix**; else **cleared**. `watch` findings alone don't block a clearance.
- `safe_rewrite` only for ads with grounded/fix findings; omit the key for cleared ads.
- Every finding carries its `citation`. No citation, no finding.
- `caveats` is mandatory. Always include: "This is a pre-flight check against Meta's published standards — Meta's review is the final gate, and account history affects it in ways this check can't see." Plus run-specific limits (no visual provided, policy page drift, LP not checked, etc.).

## 6 — Render the dashboard

```
python3 ${CLAUDE_SKILL_DIR}/scripts/render_report.py
```

Reads `findings.json`, writes `./preflight-run/dashboard.html` (dark mode: verdict summary tiles, one card per ad with its verdict banner — green Cleared / amber Fix / red Grounded — each finding with its severity tag, policy citation, and rewrite, and the full safe rewrite where one exists), and opens it.

## 7 — Report in chat

Close with: the fleet verdict (X cleared / Y fix / Z grounded of N ads); the single most dangerous finding (the one most likely to hurt the account) with its citation; the fastest path to launch (which fixes unlock which ads); and the one-sentence takeaway — *"every one of these rejections was findable before Meta saw the ad."*

---

## Notes
- **Zero API keys, no Meta login.** Policy pages are public and fetched with your built-in web tools; the renderer is stdlib Python.
- **Live policy text is the ground truth.** Never grade from memory of what Meta's rules say — Meta edits these pages, and stale rules produce confident wrong verdicts in both directions. `policy-map.json` is a bootstrap for lookup, not a source of policy content.
- **The check is the product.** The script only renders; the policy reasoning, citations, and rewrites are model judgment. Verbatim quotes on both sides — the ad phrase and the policy clause — every time.
- **Tone of the output:** a good preflight engineer, not a censor. The point is getting the ad *approved and live*, not sanding it down to nothing. Every red flag ships with the wording that gets the same message through clean.
