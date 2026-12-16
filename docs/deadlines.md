# How dates are computed

Each case collects dates from **deadline rules**. A rule says: when this event happens on a case,
add a date this many days later (or earlier). Rules are stored in the database, seeded with the
defaults below, and coordinators can change them in the admin under **Cases → Deadline rules**.

> Repatdesk is a tracking tool, not legal advice. Always read the notice and 43 CFR part 10, and
> confirm important dates with counsel.

## Anchors

| Anchor | Where the date comes from |
| --- | --- |
| Notice publication date | The `publication_date` of each Federal Register notice linked to the case. |
| Date repatriation or disposition may occur | Parsed from the notice's DATES section ("may occur on or after …"). If the notice does not state it, publication date + 30 days. |
| Institution submitted notice to National NAGPRA | The "notice submitted" date entered on the case, if the institution shares it. |
| Repatriation request sent | Each outgoing letter of kind *Repatriation request* recorded as **sent** with a date. |
| Consultation request sent | Each outgoing letter of kind *Consultation request* recorded as **sent** with a date. |

Drafts and incoming letters never start a clock.

## Default rules

| Rule | Anchor | Offset | Kind | Applies to |
| --- | --- | --- | --- | --- |
| Review the notice and decide on a response | Publication | +10 | Office target | All notices |
| Aim to send any request, comment or objection | Transfer may occur | −7 | Office target | Inventory completion, intent to repatriate, intended disposition |
| Repatriation may occur on or after this date | Transfer may occur | 0 | Regulatory milestone | Inventory completion, intent to repatriate |
| Disposition may occur on or after this date | Transfer may occur | 0 | Regulatory milestone | Intended disposition |
| National NAGPRA review of the submitted notice ends | Notice submitted | +21 | Regulatory milestone | All cases |
| Institution's written response to the repatriation request is due | Repatriation request sent | +90 | Regulatory | Cases of kind *Cultural items* |
| Follow up if the institution has not answered the request | Repatriation request sent | +30 | Office target | All cases |
| Follow up if consultation has not been scheduled | Consultation request sent | +30 | Office target | All cases |

**Milestones** are dates that pass rather than tasks to complete, such as the date repatriation may
occur. They show as "passed" afterwards and never count as overdue.

## Behaviour

- Dates are recomputed whenever a notice is linked, a letter is saved, moved or deleted, the case's
  kind or "notice submitted" date changes, or a rule is edited.
- Recomputing is idempotent. A date already marked done is kept even if its anchor goes away; open
  dates whose anchor goes away are removed.
- A case linked to an original notice and its correction gets dates from both, each labelled with
  the notice it came from, so nothing is hidden. Mark the superseded ones done.
- Staff can add **custom dates** to any case (for example a council vote). They are never recomputed.
- `python manage.py recompute_deadlines --all` recomputes every case, for example after bulk changes.

## Notice types

Repatdesk classifies notices by their title:

| Title begins with | Type | Case kind when opened |
| --- | --- | --- |
| Notice of Inventory Completion | Inventory completion | Ancestors and associated funerary objects |
| Notice of Intent to Repatriate | Intent to repatriate | Cultural items |
| Notice of Intended Disposition | Intended disposition | Disposition (Federal or Tribal lands) |
| anything else mentioning NAGPRA | Other | Other |

"Correction" or "Amendment" in the heading marks a correction of an earlier notice.
