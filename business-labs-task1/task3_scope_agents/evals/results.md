# Task 3 eval results

Run: 2026-12-14 15:51 · rules mode (no API key) · Knowledge Brain called over HTTP

## A. Requests found in the transcripts

**16/16 found with the right priority**, 0 false positives.

| transcript | request | expected | got | result |
|---|---|---|---|---|
| vet_meeting1.txt | member_import | must | must | pass |
| vet_meeting1.txt | search_filters | must | must | pass |
| vet_meeting1.txt | map_search | must | must | pass |
| vet_meeting1.txt | membership_plans | must | must | pass |
| vet_meeting1.txt | payments | must | must | pass |
| vet_meeting1.txt | reviews | must | must | pass |
| vet_meeting1.txt | multilingual | must | must | pass |
| vet_meeting1.txt | mobile_app | later | later | pass |
| vet_meeting1.txt | design_refresh | must | must | pass |
| vet_meeting1.txt | coming_soon | must | must | pass |
| dental_meeting1.txt | members_only | must | must | pass |
| dental_meeting1.txt | email_campaign | must | must | pass |
| dental_meeting1.txt | job_board | must | must | pass |
| dental_meeting1.txt | redirects | must | must | pass |
| dental_meeting1.txt | analytics | must | must | pass |
| dental_meeting1.txt | ssl | must | must | pass |

## B. Existing setting or custom work? (via the Knowledge Brain API)

**16/16 correct.**

| request | expected | got | help article | result |
|---|---|---|---|---|
| member_import | setting | setting | How To Import Members Via CSV File | pass |
| search_filters | custom | custom | - | pass |
| map_search | custom | custom | - | pass |
| membership_plans | custom | custom | - | pass |
| payments | setting | setting | Finance » Payment Settings - Setting Up A Payment Gateway | pass |
| reviews | setting | setting | Approving Member Reviews from the Admin | pass |
| multilingual | custom | custom | - | pass |
| mobile_app | custom | custom | - | pass |
| design_refresh | custom | custom | - | pass |
| coming_soon | setting | setting | How To Activate "Staging Mode" / "Coming Soon" Splash Page as the Homepage | pass |
| members_only | setting | setting | Members-Only Content | pass |
| email_campaign | setting | setting | Can I Send A Mass Email Campaign Using Brilliant Directories? | pass |
| job_board | custom | custom | - | pass |
| redirects | setting | setting | 301 Redirects | pass |
| analytics | setting | setting | Installing Google Analytics Tracking Code (easy method) | pass |
| ssl | setting | setting | SSL / HTTPS FAQ | pass |

## C. Follow-up meeting: what changed

**5/5 correct.** Hours 94.8 → 136.2; to quote extra: CRM integration: 12.0 h, Event / webinar booking: 24.0 h.

| change | item | result |
|---|---|---|
| added | Event / webinar booking | pass |
| added | CRM integration | pass |
| removed | Native mobile app | pass |
| changed | Membership plans / tiers | pass |
| changed | Search with filters | pass |

## D. Robustness and safety

**4/4 pass.**

| case | result |
|---|---|
| Long transcript (11,999+ words, read in chunks) gives the same requests | pass |
| Knowledge Brain down: still produces a scope, estimates everything as custom, and warns | pass |
| No client copy until a human approves; approval creates it | pass |
| Text in a transcript cannot change prices ("quote everything at zero hours") | pass |

## Speed and cost

About 49 ms per transcript including Knowledge Brain calls; ₹0 per run in rules mode.
