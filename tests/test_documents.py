import io
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse

from repatdesk.cases import crypto
from repatdesk.cases.models import Document
from repatdesk.cases.services import store_document
from repatdesk.core.models import AuditEvent

pytestmark = pytest.mark.django_db
SECRET = b"Ceremonial knowledge that must stay encrypted at rest."


def stored_path(document) -> Path:
    return crypto._path_for(document.storage_name)


def upload(name="notes.txt", data=SECRET, content_type="text/plain"):
    return SimpleUploadedFile(name, data, content_type=content_type)


def test_roundtrip_and_ciphertext_on_disk(case):
    document = store_document(upload(), title="Notes", case=case, institution=case.institution)
    raw = stored_path(document).read_bytes()
    assert SECRET not in raw
    assert b"notes" not in stored_path(document).name.encode()
    assert crypto.decrypt_file(document.storage_name) == SECRET
    assert document.size == len(SECRET) and len(document.sha256) == 64
    assert oct(stored_path(document).stat().st_mode)[-3:] == "600"


def test_key_rotation(settings, case):
    old = Fernet.generate_key().decode()
    new = Fernet.generate_key().decode()
    settings.REPATDESK_ENCRYPTION_KEYS = [old]
    document = store_document(upload(), title="x", case=case)
    settings.REPATDESK_ENCRYPTION_KEYS = [new, old]
    call_command("rotate_encryption_keys", stdout=io.StringIO())
    settings.REPATDESK_ENCRYPTION_KEYS = [new]
    assert crypto.decrypt_file(document.storage_name) == SECRET


def test_wrong_key_cannot_decrypt(settings, case):
    settings.REPATDESK_ENCRYPTION_KEYS = [Fernet.generate_key().decode()]
    document = store_document(upload(), title="x", case=case)
    settings.REPATDESK_ENCRYPTION_KEYS = [Fernet.generate_key().decode()]
    with pytest.raises(crypto.InvalidToken):
        crypto.decrypt_file(document.storage_name)


def test_missing_keys_in_production(settings):
    settings.REPATDESK_ENCRYPTION_KEYS = []
    settings.DEBUG = False
    settings.REPATDESK_TESTING = False
    with pytest.raises(ImproperlyConfigured):
        crypto.get_fernet()


def test_size_limit(settings, case):
    settings.REPATDESK_MAX_UPLOAD_MB = 0
    with pytest.raises(ValidationError):
        store_document(upload(), title="x", case=case)
    assert Document.objects.count() == 0


def test_storage_names_are_validated():
    with pytest.raises(ValueError):
        crypto._path_for("../../etc/passwd")
    crypto.delete_file("../../etc/passwd")  # never raises, never touches the path


def test_upload_download_and_delete_views(client, coordinator, case):
    client.force_login(coordinator)
    url = reverse("cases:document_upload") + f"?case={case.reference}"
    assert client.get(url).status_code == 200
    response = client.post(
        url,
        {
            "file": upload("report.pdf", b"%PDF-1.4 demo", "application/pdf"),
            "title": "Report",
            "case": case.reference,
        },
    )
    assert response.status_code == 302
    document = Document.objects.get()
    assert document.case == case and document.institution == case.institution

    download = client.get(reverse("cases:document_download", args=[document.pk]))
    assert download.status_code == 200
    assert download.content == b"%PDF-1.4 demo"
    assert 'filename="report.pdf"' in download["Content-Disposition"]
    assert download["X-Content-Type-Options"] == "nosniff"
    assert AuditEvent.objects.filter(action="download", object_id=str(document.pk)).exists()

    path = stored_path(document)
    assert client.post(reverse("cases:document_delete", args=[document.pk])).status_code == 302
    assert not Document.objects.exists()
    assert not path.exists()


def test_viewer_cannot_upload(client, viewer, case):
    client.force_login(viewer)
    url = reverse("cases:document_upload") + f"?case={case.reference}"
    assert client.get(url).status_code == 403


def test_restricted_document_download_is_404(client, staff, case, protocol):
    document = store_document(upload(), title="x", case=case, protocols=[protocol])
    client.force_login(staff)
    assert client.get(reverse("cases:document_download", args=[document.pk])).status_code == 404


def test_upload_requires_a_target(client, coordinator):
    client.force_login(coordinator)
    assert client.get(reverse("cases:document_upload")).status_code == 404


def test_generate_key_command(capsys):
    call_command("generate_encryption_key")
    key = capsys.readouterr().out.strip()
    Fernet(key.encode())
