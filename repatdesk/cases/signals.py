"""Keep computed deadlines in step with the records they depend on."""

from __future__ import annotations

from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from repatdesk.cases import crypto
from repatdesk.cases.deadlines import recompute_case_deadlines
from repatdesk.cases.models import Case, Correspondence, DeadlineRule, Document

CASE_FIELDS_THAT_MOVE_DATES = {"kind", "notice_submitted_on"}


@receiver(post_save, sender=Case)
def case_saved(sender, instance: Case, created, raw=False, update_fields=None, **kwargs):
    if raw:
        return
    if update_fields is None or CASE_FIELDS_THAT_MOVE_DATES & set(update_fields):
        recompute_case_deadlines(instance)


@receiver(pre_save, sender=Correspondence)
def remember_previous_case(sender, instance: Correspondence, raw=False, **kwargs):
    instance._previous_case_id = None
    if instance.pk and not raw:
        instance._previous_case_id = (
            Correspondence.objects.filter(pk=instance.pk).values_list("case_id", flat=True).first()
        )


@receiver(post_save, sender=Correspondence)
def correspondence_saved(sender, instance: Correspondence, raw=False, **kwargs):
    if raw:
        return
    case_ids = {instance.case_id, getattr(instance, "_previous_case_id", None)} - {None}
    for case in Case.objects.filter(pk__in=case_ids):
        recompute_case_deadlines(case)


@receiver(post_delete, sender=Correspondence)
def correspondence_deleted(sender, instance: Correspondence, **kwargs):
    if instance.case_id:
        case = Case.objects.filter(pk=instance.case_id).first()
        if case:
            recompute_case_deadlines(case)


@receiver(post_save, sender=DeadlineRule)
@receiver(post_delete, sender=DeadlineRule)
def rule_changed(sender, instance: DeadlineRule, raw=False, **kwargs):
    if raw:
        return
    for case in Case.objects.open():
        recompute_case_deadlines(case)


@receiver(post_delete, sender=Document)
def document_deleted(sender, instance: Document, **kwargs):
    crypto.delete_file(instance.storage_name)
