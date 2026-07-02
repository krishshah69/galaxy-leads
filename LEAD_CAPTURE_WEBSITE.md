# Lead-Capture Website Strategy

**Purpose:** Consent-based inbound lead generation for Galaxy's B2B smart-home business.  
**Status:** Strategy document (not yet built)  
**Target audience:** New homeowners in Mumbai (after they've bought/moved into a flat)

---

## Why a lead-capture website?

The `galaxy-leads` pipeline gets you **channel partners** (designers, architects, builders) and **timing signals** (which buildings are finishing soon). But for **direct homeowner contact**, a consent-based inbound funnel is the right move because:

1. **DPDP compliance:** Cold-calling homeowners via scraped/registration data is legally risky. A landing page where they opt-in (give you their phone voluntarily) is clean.
2. **Better conversion:** Someone who clicks "Get a free design consult" is far warmer than a cold call.
3. **Higher credibility:** You're positioning as a helpful partner, not a stranger from a lead list.
4. **Lower cost:** Paid ads to a landing page is cheaper than hiring sales reps to cold-call 10,000 names.

---

## Website structure

### Page 1: Hero / Lead Capture
**URL:** `/` or `smartsmarthome.in/consult` (or similar)

**Headline:** *"Your new flat deserves smart living — free design consultation for Mumbai homeowners"*

**Subheadline:** *"Get a custom smart home plan for your new flat. Zero obligation, expert advice from Galaxy."*

**Form fields:**
```
- Name (text)
- Phone (tel, +91 format)
- Email (email)
- Building name or address (text)
- Move-in date or timeline (date/select)
- Budget range (select: 1-5L, 5-10L, 10L+)
- Interests (checkboxes: lighting, AC control, security, entertainment, all)
- [Submit] button
```

**Copy tone:** Helpful, not salesy. "We'll send you a personalized automation plan for your flat — no pressure, no follow-up unless you ask."

**Below the fold:** 3-4 benefit callouts:
- "⚡ Handpicked products (quality + value)"
- "🏠 Designed for your space"
- "📱 Easy setup, lifetime support"

**CTA button:** "Get My Free Plan"

### Page 2: Post-Submit / Thank You
**URL:** `/thank-you` (shown after form submit)

**Message:** *"Thanks! We'll send a personalized smart-home plan for [Building Name] within 24 hours via WhatsApp."*

**Next steps shown:**
1. Save our WhatsApp number
2. Expected delivery time
3. What to expect (PDF plan, product recommendations, budget breakdown)

**Optional:** Email confirmation + resend button

### Page 3: "For Interior Designers" (Partner signup)
**URL:** `/partner` or `/designer`

**Headline:** *"Grow your projects with Galaxy's smart-home solutions"*

**Form fields:**
```
- Studio/company name
- Contact name
- Phone
- Email
- Service area (select: Bandra, Andheri, etc. — multi-select)
- Interested in: (checkboxes: referral commissions, white-label solutions, co-marketing)
- [Get Started] button
```

**Copy:** Position as a partnership, not a supplier relationship. "We handle the smart-home spec, installation, and support. You keep the client happy and grow your margins."

---

## Lead flow & integration with galaxy-leads pipeline

```
┌─ Paid Ad (Instagram, Google) ──→ [Landing Page] ──→ [Form Submit]
│                                                           │
│                                                           ↓
│                                              [Leads Database / CRM]
│                                                           │
└─ Organic / Designer Referral ──→ [Partner Page] ──→ [Partner DB]
                                                           │
                                                           ↓
                                              [Segment by building + date]
                                                           │
                                                           ↓
                                      [Cross-reference vs MahaRERA projects]
                                       (from `run_homeowner.py`)
                                                           │
                                                           ↓
                                    [Auto-assign to nearby interior designers]
                                       (from `run_channel.py`)
                                                           │
                                                           ↓
                                      [Sales workflow: reach out to designer
                                       + give homeowner's info + incentive]
```

**Workflow:**
1. Homeowner submits form → stored in database/CRM
2. Daily job matches them against MahaRERA projects (building name)
3. If building found in RERA data, extract the builder's phone + ETA
4. Find 2-3 nearby interior designers (from channel pipeline) who've worked in that area
5. Send to designer: "You have a warm lead in your area (Bandra, moving in Sept) — here's their phone. Close this and you get a commission / referral fee."
6. Designer calls homeowner → Galaxy installs the automation → everyone wins

---

## Messaging & copy strategy

### Problem statement (what you're solving):
*"New flats in Mumbai are beautiful — but without smart automation, they're painful. Manual switches everywhere. No security while you're away. Expensive ACs. We fix that."*

### Social proof (needed):
- 50+ installations in Mumbai
- 4.8★ on Google (once you have it)
- Testimonials: "Made my flat feel like a luxury project" — client name, building, date

### Value prop:
- **Handpicked products** (not the cheapest, not the most expensive — the right fit)
- **Design-first** (we work with your interior designer, not against them)
- **Support** (install + train + 5-year warranty, not a one-time sale)

### Call-to-action variations (for different ad placements):
- Google Ads (search): "Free Smart Home Plan — Schedule Yours Today"
- Instagram (feed): "Your new flat just got smarter 🏠✨"
- Instagram (stories): "Are you still using manual switches?" [tap to learn]
- WhatsApp: "Moving into a new flat in Mumbai? Get a custom smart-home plan."

---

## Ad strategy

### Channel 1: Google Ads (Search)
**Keywords:** 
```
new flat automation mumbai
smart home for new apartment
smart home installation mumbai
home automation for new construction
interior designer mumbai smart home
```

**Budget:** Start with ₹5,000/month; scale if CPA < ₹1,000

**Landing page:** `/consult` (or `/` if you build the full site)

**Expected:** Low volume, high intent (people actively searching for this solution)

### Channel 2: Instagram (Feed + Reels + Stories)
**Audience targeting:** 
```
- Age 28–45 (likely homebuyers)
- Location: Mumbai
- Interests: interior design, home improvement, technology, luxury
- Recently engaged with: home decor pages, architect pages, real estate pages
- Income: upper-middle class (people who can afford smart home automation)
```

**Content types:**
- Before/after: old flat vs smart flat (manual switches → app control)
- 15-sec reel: "One tap controls everything" (lights, AC, door lock)
- Carousel: benefits (energy savings, security, convenience, value add)
- User testimonial: homeowner showing off their installation

**Budget:** Start with ₹3,000–5,000/month; scale based on CPA

**Landing page:** Drive to `/consult`

### Channel 3: Referral (Interior designers + builders)
**Mechanic:** 
- Interior designers already in your `run_channel.py` output get a personal email: "We found your studio in Mumbai and thought you'd be interested in a partnership."
- Link to `/partner` page
- Offer: ₹5,000–₹10,000 commission per successful installation (or 10–15% white-label margin)

**Budget:** Minimal (just the commission/margin you pay out)

---

## Tech stack & implementation

### Minimal MVP (Week 1–2)
- **Landing page builder:** Webflow, Wix, or custom HTML
  - Form backend: Formspree, Airtable, or simple Google Form → Sheets
  - No database needed yet; CSV export is fine
- **Hosting:** Vercel (free), Netlify (free), or Hostinger (₹200/mo)
- **Domain:** `.in` domain via GoDaddy or BigRock (₹500–1000/year)

### Mid-scale (Month 2–3)
- **Database:** simple PostgreSQL on Render (free tier) or Supabase (free tier)
- **Backend:** Node.js + Express (or Python + Flask) to handle form submissions
- **CRM integration:** Zapier to push leads into your CRM (or build a simple dashboard)
- **Email/SMS:** Twilio or AWS SNS for "thank you" + daily digest emails to your sales team

### Full-scale (Month 4+)
- **Custom React frontend** (if form complexity grows)
- **Admin dashboard:** see all leads, assign to designers, track conversions
- **Analytics:** GA4 + Hotjar (understand where users drop off)
- **A/B testing:** test headline variants, CTA button color, form field order

---

## Expected metrics & targets

| Metric | Target | Notes |
|--------|--------|-------|
| Landing page visits/month | 500–1,000 | From paid ads |
| Form conversion rate | 5–10% | 25–100 leads/month |
| Cost per lead (CPA) | ₹500–1,000 | From Google + Instagram ads |
| Referral commission payoff | <2 months | Verify with builders/designers |
| Site speed (Lighthouse) | 80+ | Mobile-first (homebuyers search on phone) |

---

## Content to create (pre-launch)

- [ ] Hero image (flat with smart-home setup, modern aesthetic)
- [ ] 3–5 testimonial video clips (30–60 sec each; interview existing customers)
- [ ] Before/after photos (manual switches → smart setup)
- [ ] FAQ page (common objections: price, compatibility, support, installation time)
- [ ] Blog post: "5 reasons new Mumbai homeowners need smart automation" (for SEO)
- [ ] WhatsApp template: "Thanks for signing up. Here's your personalized plan..."

---

## Legal & compliance (DPDP 2023)

✅ **This approach is DPDP-compliant because:**
- Users explicitly opt-in via the form
- Privacy policy visible and accepted before submit
- Clear use case disclosed ("we'll send you a design plan + connect you with integrators")
- No third-party sharing without consent

✅ **Must-have:**
- Privacy Policy page (link in footer)
- Terms of Service page (link in footer)
- Checkbox: "I consent to being contacted via phone/WhatsApp/email"
- Unsubscribe link in every email/SMS

---

## Launch checklist

- [ ] Domain registered + DNS configured
- [ ] Landing page built and tested (mobile responsive)
- [ ] Form backend wired (test submit)
- [ ] Google Analytics / Hotjar installed
- [ ] Privacy Policy + ToS written and linked
- [ ] Google Search Console + Google Ads account set up
- [ ] Instagram Business account created + pixel installed
- [ ] Ad copy written + 3–5 ad creatives ready
- [ ] Budget allocated (start with ₹10k/month across channels)
- [ ] Thank-you email template written
- [ ] CRM / lead database ready (or Google Sheets as MVP)
- [ ] Sales workflow documented (who handles each lead, SLA for follow-up)

---

## Success metrics (first 30 days)

- 50+ form submissions
- CPA < ₹1,000
- At least 1 closed deal (homeowner → designer → Galaxy installation)
- Feedback from designers on lead quality (must be high intent, real names, real buildings)

---

## Future features (Month 6+)

- Lead scoring (auto-rank by intent: budget + timeline + building + interests)
- Automated WhatsApp drip campaign (education + social proof)
- Designer matching algorithm (assign leads to designers closest to the building)
- Referral dashboard (designers see their leads, conversions, commissions in real-time)
- Chatbot (answer FAQs before form submit to improve conversion)

---

## Budget estimate (MVP, 3 months)

| Item | Cost | Notes |
|------|------|-------|
| Domain (.in) | ₹500 | One-time |
| Hosting (Vercel/Netlify) | Free | — |
| Landing page builder (Webflow starter) | ₹2,500/mo | Or free alternatives (Carrd, Wix) |
| Google Ads | ₹5,000/mo | Minimum for testing |
| Instagram Ads | ₹3,000/mo | Paired with Google |
| Analytics / Hotjar | Free / ₹500/mo | Hotjar pro optional |
| Copywriting (freelancer) | ₹10,000 | One-time |
| Design (landing page mockup) | ₹5,000 | One-time, or DIY |
| **Total first month** | **₹26,500** | Ads + tools |
| **Month 2–3 (each)** | **₹10,500** | Ongoing ads + hosting |

**Assumption:** You're handling sales follow-up in-house (no extra headcount).

---

## Decision: Build vs partner

**Build (in-house):** Full control, branded, integrated with CRM, but takes 2–4 weeks to launch properly.

**Partner (Webflow template):** Faster (1 week), lower risk, but less customized; recommend for MVP.

**Recommendation:** Start with Webflow / Wix MVP, run ads for 30 days, validate the lead quality and CPA, then decide whether to build a custom dashboard.

---

## Next steps

1. **Decide:** Build MVP landing page this week, or use a template?
2. **Copy:** Write headline, subheadline, form copy, and 3–5 ad variations
3. **Images:** Collect 5–10 before/after photos of installations
4. **Budget:** Confirm ad spend for first month (₹10k+ recommended)
5. **CRM:** Choose where leads go (Google Sheets, Airtable, Pipedrive, or custom DB)
6. **Workflow:** Document: who follows up, when, via which channel (phone/WhatsApp/email)

---

**Status:** Ready to execute. Next session: build the MVP landing page + write copy.
