from sqlalchemy import select


class EventRepository:
    def __init__(self, table):
        self.table = table

    def cohost_ids(self, conn, event_id):
        organizers = self.table("event_organizer")
        stmt = select(organizers.c.user_id).where(
            organizers.c.event_id == event_id, organizers.c.removed_at.is_(None),
        )
        return conn.scalars(stmt).all()

    def lock_live_event(self, conn, event_id):
        events = self.table("event")
        stmt = select(events).where(events.c.event_id == event_id, events.c.deleted_at.is_(None))
        return conn.execute(stmt.with_for_update()).mappings().first()

    def owner_id(self, conn, event_id):
        events = self.table("event")
        return conn.scalar(select(events.c.owner_id).where(events.c.event_id == event_id))

    def by_id(self, conn, event_id):
        events = self.table("event")
        return conn.execute(select(events).where(events.c.event_id == event_id)).mappings().one()

    def create(self, conn, event_id, owner_id, data, source_event_id=None):
        values = dict(data, event_id=event_id, owner_id=owner_id, created_by=owner_id)
        if source_event_id is not None:
            values["source_event_id"] = source_event_id
        conn.execute(self.table("event").insert().values(**values))

    def update(self, conn, event_id, data):
        events = self.table("event")
        conn.execute(events.update().where(events.c.event_id == event_id).values(**data))

    def lock_active_categories(self, conn):
        cats = self.table("category")
        stmt = select(cats.c.category_id).where(cats.c.is_active.is_(True))
        return conn.scalars(stmt.with_for_update()).all()

    def category_ids(self, conn, event_id):
        links = self.table("event_category")
        return conn.scalars(select(links.c.category_id).where(links.c.event_id == event_id)).all()

    def active_categories_for_event(self, conn, event_id):
        links, cats = self.table("event_category"), self.table("category")
        stmt = select(links.c.category_id).join(cats, cats.c.category_id == links.c.category_id).where(
            links.c.event_id == event_id, cats.c.is_active.is_(True),
        )
        return conn.scalars(stmt).all()

    def delete_categories(self, conn, event_id):
        links = self.table("event_category")
        conn.execute(links.delete().where(links.c.event_id == event_id))

    def add_categories(self, conn, event_id, category_ids):
        links = self.table("event_category")
        conn.execute(links.insert(), [dict(event_id=event_id, category_id=c) for c in category_ids])

    def add_cohost(self, conn, organizer_id, event_id, user_id, assigned_by, at):
        conn.execute(self.table("event_organizer").insert().values(
            organizer_id=organizer_id, event_id=event_id, user_id=user_id, assigned_by=assigned_by, assigned_at=at,
        ))
