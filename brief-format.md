# Mission Control file formats

The daily refresh writes three files and publishes nothing else: `data.js`, `ledger.json` and `biz.js` (built from the ledger by `build_biz.py`). This file describes them. Times are in the owner's time zone with an offset, like `2027-01-05T10:30:00-07:00`.

## data.js

One line: `window.BRIEF={...};`

| Key | Type | What it holds |
| --- | --- | --- |
| generatedAt | text | "Tue Jan 5, 7:15am" |
| generatedIso | ISO time | when this run finished |
| nextRefresh | text | "7:15am" |
| dayName, dateLabel, dateIso | text | "Tuesday", "January 5", "2027-01-05" |
| weekend | true/false | Saturday or Sunday |
| headline | text | 1 to 2 sentences: what matters today, in the owner's voice settings |
| accent | text | 2 to 5 word tagline under the title |
| callsToday | number | calls on today's calendar |
| today | list | today's calendar, in order: `{time:"10:30", end:"11:00", start:ISO, endAt:ISO, title, note, cal, kind:"call"|"focus"|"event", link}` |
| week | list | the next 3 days: `{day:"Wed", date:"Jan 6", items:[{time, title, cal, call:true/false}]}` |
| weekStart | date | Monday of this week |
| weekEvents | list | Mon to Sun events: `{title, start, end, allDay, cal, kind, link}` (dates for all-day, ISO times otherwise) |
| glance | object | `{range:"Mon Jan 4 to Sun Jan 10", note, items:[{label, entries:[{who, when, end}]}]}` |
| inbox | list | emails that need the owner or that she's waiting on: `{group:"Active clients"|"Hot leads"|"Team"|"Everyone else", name, org, summary, status:"you"|"waiting", action, flag, link}` |
| offBoard | list | promises people made that aren't on any board: `{name, note}` |
| drafts | list | Gmail drafts written this run: `{to, subject, why, link}` |
| todos | object | `{business:[], life:[], found:false}` (live to-dos come from Todoist on the page) |
| flags | list | things that look wrong: `{level:"warn"|"info", text}` |
| money | list | money in the last few days or due soon: `{label, amount:"$1,500.00", when:"Jan 4", dir:"in"|"due"}` |
| projects | list | active client projects: `{client, project, start, end, eventId}` |
| kickoffs | list | `{who, date}` |
| ooo | list | time off: `{start, end, label}` |
| portal | list | only when the portal is NOT Kitchen (Kitchen is read live by the page): new client messages and comments `{id, who, at:ISO, where, kind:"comment"|"message", text, link, client:true}`. Never include passwords or logins: write "Login details shared" instead. |

## ledger.json

The running record, newest scan merged in. Never delete rows; skip any row whose `id` (the Gmail message id) is already there.

```
{ "lastScan": "2027-01-05",
  "settings": { "tz", "crm", "monthGoal", "products": {code: name}, "packages": [[keyword, value]], "affiliatePrograms": [] },
  "payments":   [{id, date, amount, client, project, link}],
  "products":   [{id, date, product: code, kind: "new"|"inst", amount, note}],
  "affiliates": [{id, date, source, amount, label}],
  "leads":      [{id, date, name, form}],
  "events":     [{id, date, type, name, detail, when, link}] }
```

Event types: `A` call booked (`when` = the appointment time), `R` call rescheduled (`when` = new time), `X` call cancelled, `P` proposal sent or viewed, `C` contract signed (`link` = the signed contract), `Q` questionnaire or form completed.

## biz.js

Built, never hand-written: `python3 build_biz.py ledger.json biz.js`
