from django.db import migrations


def seed(apps, schema_editor):
    from repatdesk.letters.builtin import TEMPLATES

    LetterTemplate = apps.get_model("letters", "LetterTemplate")
    for item in TEMPLATES:
        values = dict(item)
        slug = values.pop("slug")
        LetterTemplate.objects.get_or_create(slug=slug, defaults={**values, "is_builtin": True})


def unseed(apps, schema_editor):
    apps.get_model("letters", "LetterTemplate").objects.filter(is_builtin=True).delete()


class Migration(migrations.Migration):
    dependencies = [("letters", "0001_initial")]

    operations = [migrations.RunPython(seed, unseed)]
