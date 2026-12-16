"""Seed the default deadline rules.

Regulatory rules follow the National NAGPRA Program's "Notices under NAGPRA"
timelines and 43 CFR part 10 as revised in 2024. Office targets are
suggestions. Coordinators can edit or switch off any rule in the admin.
"""

from django.db import migrations

TRANSFER_TYPES = ["inventory_completion", "intent_to_repatriate"]

RULES = [
    {
        "key": "review-notice",
        "label": "Review the notice and decide on a response",
        "description": "Office target for reading a new notice, checking its determinations "
        "and deciding whether to request repatriation, comment or object.",
        "anchor": "publication",
        "offset_days": 10,
        "kind": "internal",
        "citation": "Office practice",
        "sort_order": 10,
    },
    {
        "key": "request-target",
        "label": "Aim to send any request, comment or objection",
        "description": "A one-week buffer before repatriation or disposition may occur, so a "
        "request or objection reaches the institution in time.",
        "anchor": "transfer",
        "offset_days": -7,
        "kind": "internal",
        "citation": "Office practice",
        "notice_types": [*TRANSFER_TYPES, "intended_disposition"],
        "sort_order": 20,
    },
    {
        "key": "transfer-may-occur",
        "is_milestone": True,
        "label": "Repatriation may occur on or after this date",
        "description": "Repatriation may not happen until 30 days after the notice is "
        "published. The date is read from the notice's DATES section when present.",
        "anchor": "transfer",
        "offset_days": 0,
        "kind": "regulatory",
        "citation": "Notice DATES section; 43 CFR 10.9 and 10.10 (30 days after publication)",
        "notice_types": TRANSFER_TYPES,
        "sort_order": 30,
    },
    {
        "key": "disposition-may-occur",
        "is_milestone": True,
        "label": "Disposition may occur on or after this date",
        "description": "Disposition of ancestors or cultural items from Federal or Tribal "
        "lands may not happen until the date stated in the notice.",
        "anchor": "transfer",
        "offset_days": 0,
        "kind": "regulatory",
        "citation": "Notice DATES section; 43 CFR 10.7",
        "notice_types": ["intended_disposition"],
        "sort_order": 31,
    },
    {
        "key": "nps-review",
        "is_milestone": True,
        "label": "National NAGPRA review of the submitted notice ends",
        "description": "The National NAGPRA Program reviews each submitted notice within 21 "
        "days before it goes to the Federal Register.",
        "anchor": "notice_submitted",
        "offset_days": 21,
        "kind": "regulatory",
        "citation": "National NAGPRA Program, Notices under NAGPRA (21-day review)",
        "sort_order": 40,
    },
    {
        "key": "response-cultural-items",
        "label": "Institution's written response to the repatriation request is due",
        "description": "A museum or Federal agency has 90 days to respond in writing to a "
        "request for repatriation of cultural items.",
        "anchor": "repatriation_request",
        "offset_days": 90,
        "kind": "regulatory",
        "citation": "43 CFR 10.9; National NAGPRA Program, Notices under NAGPRA (90 days)",
        "case_kinds": ["cultural_items"],
        "sort_order": 50,
    },
    {
        "key": "request-follow-up",
        "label": "Follow up if the institution has not answered the request",
        "description": "Office target for checking on a repatriation request.",
        "anchor": "repatriation_request",
        "offset_days": 30,
        "kind": "internal",
        "citation": "Office practice",
        "sort_order": 55,
    },
    {
        "key": "consultation-follow-up",
        "label": "Follow up if consultation has not been scheduled",
        "description": "Office target for checking on a consultation request.",
        "anchor": "consultation_request",
        "offset_days": 30,
        "kind": "internal",
        "citation": "Office practice",
        "sort_order": 60,
    },
]


def seed(apps, schema_editor):
    DeadlineRule = apps.get_model("cases", "DeadlineRule")
    for rule in RULES:
        values = {"notice_types": [], "case_kinds": [], **rule}
        key = values.pop("key")
        DeadlineRule.objects.update_or_create(key=key, defaults=values)


def unseed(apps, schema_editor):
    apps.get_model("cases", "DeadlineRule").objects.filter(
        key__in=[r["key"] for r in RULES]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("cases", "0001_initial")]

    operations = [migrations.RunPython(seed, unseed)]
