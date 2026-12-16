"""Role checks used by the views.

Roles are Django groups created on migrate:

* Viewers can read everything they are allowed to see.
* Staff can also record cases, letters, meetings, decisions and documents,
  and triage notices.
* Coordinators can also change office settings, watch terms, access
  protocols, deadline rules and letter templates, delete records, and read
  the audit log.

Access protocols are checked separately and apply to every role.
"""

from __future__ import annotations

from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin

COORDINATOR_PERMISSION = "core.change_officeprofile"


def is_coordinator(user) -> bool:
    return bool(user and user.is_authenticated and user.has_perm(COORDINATOR_PERMISSION))


class RoleRequiredMixin(LoginRequiredMixin, PermissionRequiredMixin):
    raise_exception = True

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            self.raise_exception = False
        return super().handle_no_permission()


class CoordinatorRequiredMixin(RoleRequiredMixin):
    permission_required = COORDINATOR_PERMISSION
