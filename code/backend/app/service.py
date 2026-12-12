"""Public entry point for the JoinPal backend workflows."""

import threading

from .account import AccountService
from .cohosts import CohostService
from .domain import now
from .engagement import EngagementService
from .gaps import GapService
from .governance import GovernanceService
from .hosting import HostingService
from .moderation import ModerationService
from .ownership import OwnershipService
from .polls import PollService
from .registrations import RegistrationService
from .repositories.accounts import AccountRepository
from .repositories.events import EventRepository
from .repositories.invitations import InvitationRepository
from .repositories.notifications import NotificationRepository
from .repositories.participation import ParticipationRepository
from .repositories.rooms import RoomRepository
from .repositories.snapshot import SnapshotRepository
from .services.accounts import AccountWorkflows
from .services.credentials import DEMO_PASSWORD, DUMMY_HASH, digest, hasher, password_matches, uid
from .services.events import EventWorkflows
from .services.invitations import INVITATION_NOT_FOUND, LIVE_INVITATION, NOT_INVITABLE, InvitationWorkflows
from .services.notifications import NotificationWorkflows
from .services.participation import ParticipationWorkflows
from .services.rooms import ROOM_NOT_FOUND, ROOM_TAKEN, RoomWorkflows
from .services.snapshot import DEMO_ACCOUNTS, SnapshotWorkflows

__all__ = [
    "Service", "DEMO_ACCOUNTS", "DEMO_PASSWORD", "DUMMY_HASH", "INVITATION_NOT_FOUND",
    "LIVE_INVITATION", "NOT_INVITABLE", "ROOM_NOT_FOUND", "ROOM_TAKEN",
    "digest", "hasher", "password_matches", "uid",
]


class Service(
    AccountWorkflows,
    EventWorkflows,
    InvitationWorkflows,
    NotificationWorkflows,
    ParticipationWorkflows,
    RoomWorkflows,
    SnapshotWorkflows,
    EngagementService,
    CohostService,
    ModerationService,
    GovernanceService,
    OwnershipService,
    AccountService,
    PollService,
    GapService,
    HostingService,
    RegistrationService,
):
    def __init__(self, db, settings):
        self.db, self.settings, self.t = db, settings, db.table
        self.accounts = AccountRepository(self.t)
        self.events = EventRepository(self.t)
        self.invitations = InvitationRepository(self.t)
        self.notices = NotificationRepository(self.t)
        self.participation = ParticipationRepository(self.t)
        self.rooms = RoomRepository(self.t)
        self.snapshots = SnapshotRepository(self.t)
        self._sweep_lock = threading.Lock()
        self._swept_second = None
        self._swept_mono = 0.0
        self._catalog_lock = threading.Lock()
        self._catalog_cache = None

    @staticmethod
    def _now():
        # Keep one replaceable clock for the workflows split out of this module.
        return now()
