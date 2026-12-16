"""Load fictional demonstration data.

Every tribe, institution, person and notice created here is invented. Demo
notices use ``DEMO-`` document numbers so they can never be mistaken for real
Federal Register documents, and the sync ignores them.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from repatdesk.cases.models import (
    Attendee,
    Case,
    Contact,
    Correspondence,
    Decision,
    Meeting,
)
from repatdesk.cases.services import open_case_from_notice, store_document
from repatdesk.core.models import AccessProtocol, OfficeProfile, WatchTerm
from repatdesk.notices import parsing
from repatdesk.notices.models import Notice, SyncRun
from repatdesk.notices.sync import apply_dates, apply_match

TRIBE = "Example Tribal Nation"

NOTICES = [
    # (days ago, kind, institution title part, tribes named, county, state, mni, afo)
    (
        33,
        "Notice of Inventory Completion",
        "Lakeside State University, Lakeside, MT",
        [TRIBE, "Sample Creek Band"],
        "Lone Pine County",
        "Montana",
        7,
        41,
    ),
    (
        9,
        "Notice of Intent To Repatriate Cultural Items",
        "Hartwell Museum of Natural History, Hartwell, CO",
        [TRIBE],
        "Cedar River valley",
        "Colorado",
        None,
        None,
    ),
    (
        16,
        "Notice of Inventory Completion",
        "U.S. Department of the Interior, Bureau of Example Lands, Willow Field Office, Willow, WY",
        ["Sample Creek Band"],
        "Lone Pine County",
        "Wyoming",
        3,
        12,
    ),
    (
        22,
        "Notice of Intended Disposition",
        "U.S. Department of Agriculture, Example National Forest, Ridgeview, ID",
        [TRIBE],
        "Willow Creek",
        "Idaho",
        1,
        0,
    ),
    (
        27,
        "Notice of Inventory Completion",
        "Cedar Valley Historical Society, Cedar Valley, NE",
        ["Prairie Wind Nation"],
        "Harlan County",
        "Nebraska",
        2,
        5,
    ),
    (
        4,
        "Notice of Inventory Completion Amendment",
        "Lakeside State University, Lakeside, MT",
        [TRIBE],
        "Lone Pine County",
        "Montana",
        7,
        41,
    ),
    (
        38,
        "Notice of Intent To Repatriate Cultural Items",
        "Riverside College Museum, Riverside, CA",
        ["Coastal Example Band"],
        "Bay County",
        "California",
        None,
        None,
    ),
    (
        51,
        "Notice of Inventory Completion",
        "Hartwell Museum of Natural History, Hartwell, CO",
        [TRIBE, "Prairie Wind Nation"],
        "Cedar River valley",
        "Colorado",
        11,
        96,
    ),
    (
        1,
        "Notice of Intent To Repatriate Cultural Items",
        "Example State Historical Museum, Capital City, MT",
        [TRIBE, "Sample Creek Band"],
        "Lone Pine County",
        "Montana",
        None,
        None,
    ),
]


def _long(d):
    return f"{d:%B} {d.day}, {d.year}"


def notice_text(kind, institution, tribes, place, state, published, mni, afo):
    transfer = published + timedelta(days=30)
    tribes_list = "; ".join(tribes)
    if "Cultural Items" in kind:
        what = "cultural items"
        summary = (
            f"In accordance with the Native American Graves Protection and Repatriation Act "
            f"(NAGPRA), the {institution.split(',')[0]} intends to repatriate certain cultural "
            f"items that meet the definition of objects of cultural patrimony and that have a "
            f"cultural affiliation with the Indian Tribes in this notice."
        )
        body = (
            f"A total of 14 cultural items were removed from {place}, {state}. They are a "
            "ceremonial bundle, beaded regalia and painted rawhide containers."
        )
    elif "Disposition" in kind:
        what = "human remains and cultural items"
        summary = (
            "In accordance with NAGPRA, the agency intends to carry out the disposition of human "
            f"remains removed from Federal lands near {place}, {state}."
        )
        body = f"Human remains representing, at least, {mni} individual were found near {place}."
    else:
        what = "human remains and associated funerary objects"
        summary = (
            f"In accordance with NAGPRA, the {institution.split(',')[0]} has completed an "
            "inventory of human remains and associated funerary objects and has determined that "
            "there is a cultural affiliation between the human remains and associated funerary "
            "objects and Indian Tribes in this notice."
        )
        body = (
            f"Human remains representing, at least, {mni} individuals were removed from "
            f"{place}, {state}. The {afo} associated funerary objects are shell beads, "
            "projectile points and a stone pipe."
        )
    dates = f"Repatriation of the {what} in this notice may occur on or after {_long(transfer)}."
    full = (
        f"DEMONSTRATION NOTICE — fictional data for Repatdesk.\n\n"
        f"AGENCY: National Park Service, Interior.\n\nACTION: Notice.\n\nSUMMARY: {summary}\n\n"
        f"DATES: {dates}\n\nSUPPLEMENTARY INFORMATION: {body}\n\n"
        f"Determinations\n\nThe {institution.split(',')[0]} has determined that there is a "
        f"reasonable connection between the {what} described in this notice and the "
        f"{tribes_list}.\n\nRequests for Repatriation\n\nWritten requests for repatriation may "
        "be submitted by any lineal descendant, Indian Tribe or Native Hawaiian organization "
        "not identified in this notice who shows, by a preponderance of the evidence, that "
        "the requestor is a lineal descendant or culturally affiliated."
    )
    return summary, dates, full


class Command(BaseCommand):
    help = "Load fictional demo data (tribe, institutions, notices, cases, users)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password", default="repatdesk-demo-2026", help="Password for the demo users."
        )
        parser.add_argument(
            "--force", action="store_true", help="Load even if cases already exist."
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if Case.objects.exists() and not options["force"]:
            raise CommandError("Cases already exist. Use --force to add demo data anyway.")
        today = timezone.localdate()
        User = get_user_model()

        profile = OfficeProfile.load()
        profile.tribe_name = TRIBE
        profile.office_name = "Tribal Historic Preservation Office"
        profile.address = "100 Council Road\nExample, MT 59000"
        profile.phone = "(406) 555-0100"
        profile.email = "thpo@example.org"
        profile.signatory_name = "Jordan Redcloud"
        profile.signatory_title = "Tribal Historic Preservation Officer"
        profile.auto_open_cases = OfficeProfile.AutoOpen.NEVER
        profile.save()

        for term, category in [
            (TRIBE, "tribe"),
            ("Example Nation", "tribe"),
            ("Lone Pine County", "county"),
            ("Cedar River", "place"),
            ("Willow Creek", "place"),
            ("Montana", "state"),
            ("Example Tribal Nation of the North", "exclude"),
        ]:
            WatchTerm.objects.get_or_create(term=term, category=category)

        users = {}
        for username, first, last, group in [
            ("coordinator", "Jordan", "Redcloud", "Coordinators"),
            ("staff", "Avery", "Stands", "Staff"),
            ("viewer", "Casey", "Morning", "Viewers"),
        ]:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "first_name": first,
                    "last_name": last,
                    "email": f"{username}@example.org",
                },
            )
            if created:
                user.set_password(options["password"])
                user.save()
            user.groups.add(Group.objects.get(name=group))
            users[username] = user
        coordinator, staff = users["coordinator"], users["staff"]

        committee, _ = AccessProtocol.objects.get_or_create(
            name="Cultural Committee",
            defaults={"description": "Ceremonial knowledge shared only with committee members."},
        )
        committee.members.add(coordinator)
        AccessProtocol.objects.get_or_create(
            name="Elders Council", defaults={"description": "Elders and designated staff."}
        )[0].members.add(coordinator)

        notices = []
        for days, kind, inst, tribes, place, state, mni, afo in NOTICES:
            published = today - timedelta(days=days)
            title = f"{kind}: {inst}"
            summary, dates, full = notice_text(
                kind, inst, tribes, place, state, published, mni, afo
            )
            number = f"DEMO-{published:%Y}-{len(notices) + 1:04d}"
            notice, _ = Notice.objects.get_or_create(
                document_number=number, defaults={"publication_date": published}
            )
            notice.title = title
            notice.notice_type, notice.is_correction = parsing.classify_title(title)
            name, city, st = parsing.parse_institution(title)
            notice.institution_name, notice.institution_city, notice.institution_state = (
                name,
                city,
                st,
            )
            notice.publication_date = published
            notice.abstract = summary
            notice.dates_text = dates
            notice.full_text = full
            notice.action = "Notice."
            notice.agencies = [{"name": "National Park Service", "slug": "national-park-service"}]
            notice.citation = f"91 FR {50000 + days * 37}"
            notice.html_url = ""
            apply_dates(notice)
            apply_match(notice)
            notice.save()
            notices.append(notice)

        SyncRun.objects.create(
            status=SyncRun.Status.SUCCESS,
            trigger="demo",
            since=today - timedelta(days=60),
            fetched=len(notices),
            created=len(notices),
            matched=sum(1 for n in notices if n.match_level != "none"),
            finished_at=timezone.now(),
        )

        # Cases opened from notices that name the tribe.
        def opened_after(case, notice, days=2):
            case.opened_on = notice.publication_date + timedelta(days=days)
            return case

        lakeside = opened_after(open_case_from_notice(notices[0], user=coordinator), notices[0])
        lakeside.status = Case.Status.CONSULTING
        lakeside.ancestors_count, lakeside.funerary_objects_count = 7, 41
        lakeside.summary = (
            "Seven ancestors and 41 funerary objects removed from Lone Pine County in the 1960s "
            "during reservoir construction. Committee wants reburial near the original site."
        )
        lakeside.save()
        from repatdesk.cases.services import link_notice

        link_notice(notices[5], lakeside, user=coordinator)

        hartwell_items = opened_after(open_case_from_notice(notices[1], user=staff), notices[1])
        hartwell_items.status = Case.Status.REQUESTED
        hartwell_items.save()
        hartwell_items.protocols.add(committee)

        forest = opened_after(open_case_from_notice(notices[3], user=coordinator), notices[3])
        forest.status = Case.Status.REVIEWING
        forest.save()

        hartwell_remains = opened_after(
            open_case_from_notice(notices[7], user=coordinator), notices[7]
        )
        hartwell_remains.status = Case.Status.AWAITING
        hartwell_remains.ancestors_count, hartwell_remains.funerary_objects_count = 11, 96
        hartwell_remains.save()

        notices[4].triage_status = Notice.Triage.DISMISSED
        notices[4].triage_note = "Not within our claimed area; forwarded to Prairie Wind Nation."
        notices[4].save()

        lakeside_inst = lakeside.institution
        lakeside_inst.address = "Museum of Anthropology\n1 University Drive\nLakeside, MT 59001"
        lakeside_inst.website = "https://museum.example.edu"
        lakeside_inst.save()
        rivera = Contact.objects.create(
            institution=lakeside_inst,
            name="Dr. Morgan Rivera",
            title="NAGPRA Coordinator",
            email="nagpra@museum.example.edu",
            phone="(406) 555-0144",
            is_primary=True,
        )
        Contact.objects.create(
            institution=lakeside_inst,
            name="Sam Okafor",
            title="Collections Manager",
            email="collections@museum.example.edu",
        )
        hartwell_inst = hartwell_items.institution
        hartwell_inst.address = "200 Museum Way\nHartwell, CO 80000"
        hartwell_inst.save()
        lee = Contact.objects.create(
            institution=hartwell_inst,
            name="Taylor Lee",
            title="Repatriation Manager",
            email="repatriation@hartwell.example.org",
            is_primary=True,
        )

        consult = Correspondence.objects.create(
            institution=lakeside_inst,
            case=lakeside,
            contact=rivera,
            direction="out",
            kind="consultation_request",
            status="sent",
            method="email",
            date=today - timedelta(days=3),
            subject=f"Request for NAGPRA consultation from the {TRIBE}",
            body="Dear Dr. Morgan Rivera:\n\nOn behalf of the Example Tribal Nation, the Tribal "
            "Historic Preservation Office requests consultation ...",
            created_by=coordinator,
        )
        Correspondence.objects.create(
            institution=lakeside_inst,
            case=lakeside,
            contact=rivera,
            direction="in",
            kind="response",
            status="received",
            method="email",
            date=today - timedelta(days=1),
            subject="Re: Request for NAGPRA consultation",
            body="Thank you for your letter. We would welcome a consultation meeting ...",
        )
        Correspondence.objects.create(
            institution=hartwell_inst,
            case=hartwell_items,
            contact=lee,
            direction="out",
            kind="repatriation_request",
            status="sent",
            method="mail",
            date=today - timedelta(days=6),
            subject="Request for repatriation of cultural items from Hartwell Museum",
            body="Dear Taylor Lee:\n\nThe Example Tribal Nation submits this written request ...",
            created_by=staff,
        )
        Correspondence.objects.create(
            institution=lakeside_inst,
            case=lakeside,
            direction="out",
            kind="duty_of_care",
            status="draft",
            method="email",
            subject="Duty of care consultation request from the Example Tribal Nation",
            body="Dear Dr. Morgan Rivera:\n\nUnder the duty of care ...",
            created_by=staff,
        )

        tz = timezone.get_current_timezone()
        past = Meeting.objects.create(
            institution=lakeside_inst,
            case=lakeside,
            title="Initial consultation",
            kind="consultation",
            starts_at=timezone.make_aware(
                datetime.combine(today - timedelta(days=1), time(10)), tz
            ),
            ends_at=timezone.make_aware(datetime.combine(today - timedelta(days=1), time(12)), tz),
            location="Video call",
            agenda="Introductions; review of inventory; reburial wishes; timeline.",
            notes="Museum confirmed the inventory and will hold the ancestors in a separate, "
            "closed room until transfer.",
            created_by=coordinator,
        )
        for name, affiliation, role in [
            ("Jordan Redcloud", TRIBE, "THPO"),
            ("Avery Stands", TRIBE, "Repatriation specialist"),
            ("Elder representative", TRIBE, "Cultural Committee"),
            ("Dr. Morgan Rivera", lakeside_inst.name, "NAGPRA Coordinator"),
            ("Sam Okafor", lakeside_inst.name, "Collections Manager"),
        ]:
            Attendee.objects.create(meeting=past, name=name, affiliation=affiliation, role=role)
        Decision.objects.create(
            institution=lakeside_inst,
            case=lakeside,
            meeting=past,
            decided_on=today - timedelta(days=1),
            summary="No photographs or sampling of the ancestors",
            outcome="agreed",
            decided_by="Both parties",
            created_by=coordinator,
        )
        Decision.objects.create(
            institution=lakeside_inst,
            case=lakeside,
            meeting=past,
            decided_on=today - timedelta(days=1),
            summary="Transfer to take place at the museum; Tribe sets the date",
            outcome="agreed",
            decided_by="Both parties",
            created_by=coordinator,
        )
        upcoming = Meeting.objects.create(
            institution=lakeside_inst,
            case=lakeside,
            title="Transfer planning",
            kind="transfer",
            starts_at=timezone.make_aware(
                datetime.combine(today + timedelta(days=6), time(14)), tz
            ),
            ends_at=timezone.make_aware(datetime.combine(today + timedelta(days=6), time(15)), tz),
            location="Lakeside State University",
            created_by=coordinator,
        )
        Attendee.objects.create(
            meeting=upcoming, name="Jordan Redcloud", affiliation=TRIBE, role="THPO"
        )
        Meeting.objects.create(
            institution=hartwell_inst,
            case=hartwell_items,
            title="Committee review of items",
            kind="internal",
            starts_at=timezone.make_aware(datetime.combine(today + timedelta(days=9), time(9)), tz),
            created_by=coordinator,
        )

        duty = Case.objects.create(
            title="Duty of care consultation: Hartwell Museum of Natural History",
            institution=hartwell_inst,
            kind=Case.Kind.CONSULTATION,
            status=Case.Status.CONSULTING,
            lead=staff,
            created_by=staff,
            opened_on=today - timedelta(days=45),
        )
        Correspondence.objects.create(
            institution=hartwell_inst,
            case=duty,
            contact=lee,
            direction="out",
            kind="consultation_request",
            status="sent",
            method="email",
            date=today - timedelta(days=24),
            subject="Duty of care consultation request",
            body="Dear Taylor Lee: ...",
            created_by=staff,
        )

        store_document(
            SimpleUploadedFile(
                "consultation-notes.txt",
                b"Fictional demo file. Consultation notes.\n",
                content_type="text/plain",
            ),
            title="Consultation notes (signed)",
            user=coordinator,
            case=lakeside,
            institution=lakeside_inst,
            meeting=past,
        )
        store_document(
            SimpleUploadedFile(
                "committee-guidance.txt", b"Fictional demo file.\n", content_type="text/plain"
            ),
            title="Committee guidance on handling",
            user=coordinator,
            case=hartwell_items,
            institution=hartwell_inst,
            protocols=[committee],
        )
        consult.refresh_from_db()

        # Earlier work is done: tick off tasks that fell due before today.
        from repatdesk.cases.models import Deadline

        Deadline.objects.filter(
            case__in=[lakeside, hartwell_remains], due_date__lt=today, is_milestone=False
        ).update(completed_at=timezone.now(), completed_by=coordinator)

        self.stdout.write(
            self.style.SUCCESS(
                "Demo data loaded. Sign in as coordinator, staff or viewer with the password "
                f"'{options['password']}'. Change or delete these accounts before real use."
            )
        )
