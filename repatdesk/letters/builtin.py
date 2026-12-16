"""Built-in letter templates.

Each office should read these and adapt them to its own voice, protocols and
legal advice. They are seeded once; later edits in the browser are kept.
"""

SIGNATURE = """Sincerely,

{{ signatory_name }}
{{ signatory_title }}
{{ office_name }}, {{ tribe_name }}{% if case_reference %}

Our reference: {{ case_reference }}{% endif %}"""

NOTICE_REF = (
    '{% if notice_title %}, published in the Federal Register as "{{ notice_title }}"'
    "{% if notice_citation %} ({{ notice_citation }}){% endif %}"
    "{% if notice_publication_date %} on {{ notice_publication_date }}{% endif %}{% endif %}"
)

TEMPLATES = [
    {
        "slug": "consultation-request",
        "name": "Request to begin consultation",
        "kind": "consultation_request",
        "sort_order": 10,
        "description": "Ask an institution to consult on ancestors and cultural items that may "
        "be connected to the tribe.",
        "subject": "Request for NAGPRA consultation from the {{ tribe_name }}",
        "body": """{{ salutation }}:

On behalf of the {{ tribe_name }}, the {{ office_name }} requests consultation with {{ institution_name }} under the Native American Graves Protection and Repatriation Act (NAGPRA), 25 U.S.C. 3001 et seq., and its regulations at 43 CFR part 10"""
        + NOTICE_REF
        + """.

We ask to consult on any ancestors, funerary objects, sacred objects and objects of cultural patrimony in your collections that may be connected to our people or to the lands we have occupied. To prepare, please send:

1. Inventories and summaries that may relate to the {{ tribe_name }}, including updates made under the 2024 regulations;
2. Records of how and where the ancestors and items were acquired, including site, county and state;
3. Any record of treatment, storage, handling, testing or research.

Please contact {% firstof signatory_name "our office" %} at {% firstof office_email office_phone "the address above" %} to schedule a consultation meeting. Information the {{ tribe_name }} shares during consultation is confidential and may not be disclosed without our consent.

"""
        + SIGNATURE,
    },
    {
        "slug": "repatriation-request-ancestors",
        "name": "Repatriation request: ancestors and funerary objects",
        "kind": "repatriation_request",
        "sort_order": 20,
        "description": "Formal written request to repatriate ancestors and associated funerary "
        "objects, usually after a notice of inventory completion.",
        "subject": "Request for repatriation of ancestors from {{ institution_name }}",
        "body": """{{ salutation }}:

The {{ tribe_name }} submits this written request for the repatriation of the ancestors and associated funerary objects in the possession or control of {{ institution_name }}"""
        + NOTICE_REF
        + """, under 25 U.S.C. 3005 and 43 CFR part 10.
{% if ancestors_count %}
Our records show the minimum number of individuals as {{ ancestors_count }}{% if funerary_objects_count %} and {{ funerary_objects_count }} associated funerary objects{% endif %}.
{% endif %}
Please confirm in writing that you have received this request. Until the ancestors come home, we ask that they be cared for according to the {{ tribe_name }}'s wishes and that there be no exhibition, access, research, sampling or photography without our free, prior and informed consent.

We will contact you to arrange the transfer. The {{ tribe_name }} will decide the timing, the people present and the handling of the ancestors during their return.

"""
        + SIGNATURE,
    },
    {
        "slug": "repatriation-request-cultural-items",
        "name": "Repatriation request: cultural items",
        "kind": "repatriation_request",
        "sort_order": 30,
        "description": "Formal written request to repatriate unassociated funerary objects, "
        "sacred objects or objects of cultural patrimony.",
        "subject": "Request for repatriation of cultural items from {{ institution_name }}",
        "body": """{{ salutation }}:

The {{ tribe_name }} submits this written request for the repatriation of cultural items in the possession or control of {{ institution_name }}"""
        + NOTICE_REF
        + """, under 25 U.S.C. 3005 and 43 CFR part 10.

The items we request are identified in the enclosed list. We can provide information on their cultural affiliation and on their status as unassociated funerary objects, sacred objects or objects of cultural patrimony during consultation; any information we share is confidential.

Please respond to this request in writing within 90 days of receiving it, as the regulations require, and confirm that the items will not be exhibited, loaned, researched or handled without our consent while the request is pending.

"""
        + SIGNATURE,
    },
    {
        "slug": "information-request",
        "name": "Request for inventories and records",
        "kind": "information_request",
        "sort_order": 40,
        "description": "Ask for inventories, summaries, catalog records and accession files.",
        "subject": "Request for NAGPRA inventories and records",
        "body": """{{ salutation }}:

The {{ office_name }} of the {{ tribe_name }} requests copies of the following records held by {{ institution_name }}"""
        + NOTICE_REF
        + """:

1. NAGPRA inventories and summaries, and any updates, that list or may relate to the {{ tribe_name }};
2. Catalog, accession and loan records for the ancestors and items concerned;
3. Field notes, maps and site records showing where they were removed;
4. Records of any testing, sampling, research, exhibition or photography.

Please send the records electronically to {% firstof office_email "our office" %}. We ask that these records and any information we provide be kept confidential.

"""
        + SIGNATURE,
    },
    {
        "slug": "notice-comment",
        "name": "Comment, correction or objection on a notice",
        "kind": "notice_comment",
        "sort_order": 50,
        "description": "Respond to a published notice before repatriation or disposition may "
        "occur.",
        "subject": "{{ tribe_name }} response to Federal Register notice {{ notice_document_number }}",
        "body": """{{ salutation }}:

The {{ tribe_name }} writes regarding the notice{% if notice_title %} "{{ notice_title }}"{% endif %}{% if notice_citation %} ({{ notice_citation }}){% endif %}{% if notice_publication_date %}, published on {{ notice_publication_date }}{% endif %}.{% if notice_transfer_date %} The notice states that repatriation may occur on or after {{ notice_transfer_date }}.{% endif %}

[Explain the correction, additional information or objection here, for example a missing tribe, an error in the determinations, or a competing request.]

We ask that no transfer occur until {{ institution_name }} has consulted with the {{ tribe_name }} on this response. Please confirm receipt in writing.

"""
        + SIGNATURE,
    },
    {
        "slug": "duty-of-care",
        "name": "Duty of care consultation",
        "kind": "duty_of_care",
        "sort_order": 60,
        "description": "Consult on storage, treatment and handling, and require consent for "
        "exhibition, access and research.",
        "subject": "Duty of care consultation request from the {{ tribe_name }}",
        "body": """{{ salutation }}:

Under the duty of care in the 2024 NAGPRA regulations (43 CFR part 10), the {{ tribe_name }} requests consultation with {{ institution_name }} on the storage, treatment and handling of ancestors and cultural items that may be connected to our people.

Until consultation is complete, we ask that {{ institution_name }}:

1. Not exhibit, loan, photograph, sample or allow research on these ancestors or items without the {{ tribe_name }}'s free, prior and informed consent;
2. Tell us how and where they are stored, and who has access to them;
3. Allow us to arrange for traditional care where our protocols call for it.

Please contact {% firstof signatory_name "our office" %} at {% firstof office_email office_phone "the address above" %} to arrange a time to consult.

"""
        + SIGNATURE,
    },
    {
        "slug": "meeting-follow-up",
        "name": "Consultation meeting follow-up",
        "kind": "follow_up",
        "sort_order": 70,
        "description": "Confirm what was agreed in a consultation meeting.",
        "subject": "Follow-up to our consultation with the {{ tribe_name }}",
        "body": """{{ salutation }}:

Thank you for meeting with representatives of the {{ tribe_name }}. This letter records our understanding of what was discussed and agreed.

Agreed:
1. [Decision]
2. [Decision]

Next steps:
1. [Action, who, by when]

If your understanding differs, please tell us in writing within 30 days. Information the {{ tribe_name }} shared during consultation is confidential.

"""
        + SIGNATURE,
    },
]
