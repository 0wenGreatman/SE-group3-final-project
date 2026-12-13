"""F23/F24/F25 and FR-073/FR-079 transactions on disposable real MySQL."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import uuid
import pytest
from sqlalchemy import select, text
from app.domain import now
from app.governance import GovernanceInput
from app.moderation import OptionInput, ReportDecision
from test_api import app, client, fresh_rate_limits, post, login, create_event, create_invite_event, form
from test_governance import (
    VALUES, accepted_transfer, admin, member, nominate, reopen, scalar, session_for, transfer,
)


@pytest.fixture(autouse=True)
def active_accounts(app):
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET account_status='ACTIVE',email_verified_at=NOW() WHERE user_id IN ('luffy','zoro','nami','sanji')"))


def patch(client, path, data, expected=200):
    response = client.patch('/api' + path, json=data)
    assert response.status_code == expected, response.text
    return response.json()


def cohost(app, eid, member='zoro'):
    with app.state.db.engine.begin() as conn:
        conn.execute(text("INSERT INTO event_organizer VALUES (:id,:event,:member,'luffy',NOW(),NULL)"),
                     dict(id=str(uuid.uuid4()), event=eid, member=member))


def prepared(app, client):
    eid = create_event(client)
    cohost(app, eid)
    admin(app, client)
    post(client, '/admin/members/luffy/prepare-suspension', VALUES)
    post(client, '/admin/members/luffy/suspend', VALUES)
    return eid


def report(client, eid, **extra):
    return post(client, '/reports', {'eventId':eid, 'reasonId':'RR-001', 'explanation':'具體說明', **extra}, 201)['id']


def review(app, client, visibility='PUBLIC'):
    eid = create_event(client)
    login(client, 'zoro')
    rid = post(client, f'/events/{eid}/registrations', expected=201)['id']
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET visibility=:visibility,start_at=:start,end_at=:end,registration_end_at=:deadline WHERE event_id=:id"),
                     dict(id=eid, visibility=visibility, start=now()-timedelta(hours=2), end=now()-timedelta(hours=1), deadline=now()-timedelta(hours=4)))
        conn.execute(text("INSERT INTO check_in (checkin_id,registration_id,operator_id,method,checked_at) VALUES (:id,:rid,'zoro','SELF',NOW())"), dict(id=str(uuid.uuid4()), rid=rid))
    return eid, post(client, f'/events/{eid}/reviews', {'rating': 5, 'text': '活動心得'}, 201)['id']


def test_reports_visibility_validation_and_role(app, client):
    eid = create_event(client)
    post(client, '/auth/logout')
    post(client, '/reports', dict(eventId=eid, reasonId='RR-001', explanation='說明'), 401)
    login(client, 'sanji')
    for values in ({}, dict(eventId=eid, reviewId='x'), dict(eventId=eid, explanation=' '),
                   dict(eventId=eid, explanation='😀'*1001), dict(eventId=eid, reasonId='missing')):
        post(client, '/reports', {'reasonId':'RR-001','explanation':'說明', **values}, 422)
    case = report(client, eid, explanation='😀'*1000)
    assert scalar(app, 'SELECT explanation FROM report WHERE report_id=:id', id=case) == '😀'*1000
    assert client.get('/api/admin/reports').status_code == 403
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE event SET visibility='INVITATION_ONLY' WHERE event_id=:id"), dict(id=eid))
    post(client, '/reports', dict(eventId=eid, reasonId='RR-001', explanation='說明'), 404)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET email_verified_at=NULL WHERE user_id='sanji'"))
    post(client, '/reports', dict(eventId=eid, reasonId='RR-001', explanation='說明'), 403)


def test_case_closing_is_not_content_enforcement_and_full_history(app, client):
    eid = create_event(client)
    case = report(client, eid)
    admin(app, client)
    for values in ({'status':'INVALID'}, {'status':'CLOSED','result':'SUBSTANTIATED'},
                   {'status':'CLOSED','result':'INVALID','note':'原因'}, {'status':'IN_PROGRESS','note':'字'*1001}):
        patch(client, f'/admin/reports/{case}', values, 422)
    patch(client, f'/admin/reports/{case}', dict(status='IN_PROGRESS',note='正在處理'))
    patch(client, f'/admin/reports/{case}', dict(status='CLOSED',result='SUBSTANTIATED',note='😀'*1000))
    rows = client.get('/api/admin/reports').json()['reports']
    assert next(r for r in rows if r['id']==case)['note'] == '😀'*1000
    assert scalar(app, "SELECT status FROM event WHERE event_id=:id", id=eid) != 'TAKEN_DOWN'
    assert scalar(app, "SELECT account_status FROM user WHERE user_id='luffy'") == 'ACTIVE'
    assert scalar(app, "SELECT COUNT(*) FROM audit_log WHERE target_id=:id AND action='HANDLE_REPORT'", id=case) == 2


def test_report_governance_history_and_notification_audience(app, client):
    owner = member(app)
    session_for(app, client, owner)
    event_id = post(client, "/events", {"values": form(), "publish": True}, 201)["id"]

    admin(app, client)
    reason = {"name": "治理驗收 " + uuid.uuid4().hex[:8], "targets": ["EVENT"], "active": True}
    reason_id = post(client, "/admin/options/reasons", reason, 201)["id"]

    login(client, "zoro")
    registration_id = post(client, f"/events/{event_id}/registrations", expected=201)["id"]
    report_values = {"eventId": event_id, "reasonId": reason_id, "explanation": "本輪檢舉"}
    report_id = post(client, "/reports", report_values, 201)["id"]

    admin(app, client)
    patch(client, f"/admin/reports/{report_id}",
          {"status": "CLOSED", "result": "SUBSTANTIATED", "note": "本輪結案"})
    patch(client, f"/admin/options/reasons/{reason_id}", {**reason, "active": False})
    login(client, "sanji")
    post(client, "/reports", report_values, 422)
    admin(app, client)
    post(client, f"/admin/members/{owner}/suspend", VALUES, 409)
    post(client, f"/admin/events/{event_id}/takedown", VALUES)
    post(client, f"/admin/members/{owner}/suspend", VALUES)
    post(client, f"/admin/members/{owner}/restore", VALUES)

    reports = client.get("/api/admin/reports").json()["reports"]
    closed = next(row for row in reports if row["id"] == report_id)
    assert closed["eventId"] == event_id
    assert closed["reasonId"] == reason_id and closed["reasonActive"] is False
    assert closed["status"] == "CLOSED" and closed["result"] == "SUBSTANTIATED"
    assert closed["handledBy"] == "nami" and closed["note"] == "本輪結案"

    targets = {
        ("HANDLE_REPORT", report_id): ("REPORT", "status", "PENDING", "CLOSED"),
        ("UPDATE_OPTION", reason_id): ("REPORT_REASON", "is_active", 1, False),
        ("TAKE_DOWN_EVENT", event_id): ("EVENT", "status", "SCHEDULED", "TAKEN_DOWN"),
        ("SUSPEND_MEMBER", owner): ("USER", "status", "ACTIVE", "SUSPENDED"),
        ("RESTORE_MEMBER", owner): ("USER", "status", "SUSPENDED", "ACTIVE"),
    }
    with app.state.db.engine.connect() as conn:
        audit, notices = (app.state.db.table(name) for name in ("audit_log", "notification"))
        rows = conn.execute(
            audit.select().where(audit.c.target_id.in_([target for _, target in targets]))
        ).mappings().all()
        matches = [row for row in rows if (row["action"], row["target_id"]) in targets
                   and row["outcome"] == "SUCCESS"]
        assert len(matches) == len(targets)
        for row in matches:
            kind, field, old, new = targets[row["action"], row["target_id"]]
            assert row["actor_id"] == "nami" and row["target_type"] == kind
            assert row["occurred_at"] is not None
            assert row["before_state"][field] == old
            assert row["after_state"][field] == new
        notification_keys = {"governance:" + row["log_id"] for row in matches}
        delivered = conn.execute(
            select(notices.c.user_id, notices.c.event_id, notices.c.title)
            .where(notices.c.source_event_key.in_(notification_keys))
        ).all()
    assert len(delivered) == 4
    assert set(delivered) == {
        (owner, event_id, "活動已下架"), ("zoro", event_id, "活動已下架"),
        (owner, None, "帳號已停權"), (owner, None, "帳號已恢復"),
    }
    assert scalar(app, "SELECT status FROM registration WHERE registration_id=:id", id=registration_id) == "APPROVED"
    assert scalar(app, "SELECT status FROM event WHERE event_id=:id", id=event_id) == "TAKEN_DOWN"


def test_private_review_report_and_admin_removal_history(app, client):
    eid, review_id = review(app, client, 'PRIVATE_ROOM')
    login(client, 'sanji')
    response = post(client, '/reports', dict(reviewId=review_id,reasonId='RR-001',explanation='評論問題'), 201)
    assert set(response) == {'id'}
    post(client, '/reports', dict(reviewId=review_id,reasonId='RR-005',explanation='原因不適用'), 422)
    post(client, f'/admin/reviews/{review_id}/remove', VALUES, 403)
    admin(app, client)
    post(client, f'/admin/reviews/{review_id}/remove', {**VALUES,'confirmed':False}, 422)
    case = next(r for r in client.get('/api/admin/reports').json()['reports'] if r['id']==response['id'])
    assert case['reviewId']==review_id and case['reviewRating']==5 and case['createdAt']
    assert case['handledBy'] is None and case['handledAt'] is None
    post(client, f'/admin/reviews/{review_id}/remove', VALUES)
    post(client, f'/admin/reviews/{review_id}/remove', VALUES, 409)
    assert scalar(app, 'SELECT delete_source FROM review WHERE review_id=:id', id=review_id) == 'ADMIN'
    assert scalar(app, 'SELECT COUNT(*) FROM check_in c JOIN registration r USING(registration_id) WHERE r.event_id=:id', id=eid) == 1
    login(client, 'zoro')
    post(client, f'/events/{eid}/reviews', {'rating':5,'text':'再發'}, 403)
    assert client.put(f'/api/reviews/{review_id}', json={'rating':5,'text':'修改'}).status_code == 409
    post(client, '/reports', dict(reviewId=review_id,reasonId='RR-001',explanation='已刪'), 404)


def test_options_dynamic_history_unique_and_validation(app, client):
    eid = create_event(client)
    post(client, '/admin/options/categories', dict(name='新選項'), 403)
    admin(app, client)
    for values in ({'name':' '}, {'name':'😀'*31}, {'name':'名稱','active':'true'}, {'name':'名稱','targets':['EVENT']}):
        post(client, '/admin/options/categories', values, 422)
    for values in ({'name':'原因','targets':[]}, {'name':'原因','targets':['WRONG']}):
        post(client, '/admin/options/reasons', values, 422)
    name = '動態分類' + uuid.uuid4().hex[:8]
    key = post(client, '/admin/options/categories', dict(name=' '+name+' ',active=True), 201)['id']
    patch(client, f'/admin/options/categories/{key}', dict(name=name+'改名',active=False))
    post(client, '/admin/options/categories', dict(name=name+'改名'), 409)
    assert any(c['id']==key and not c['active'] for c in client.get('/api/state').json()['options']['categories'])
    assert scalar(app, "SELECT COUNT(*) FROM audit_log WHERE target_id=:id", id=key) == 2
    patch(client, '/admin/options/categories/CAT-006', dict(name='戶外',active=False))
    login(client)
    values=form(); values['title']='舊分類保留'
    response=client.put(f'/api/events/{eid}',json={'values':values,'publish':False})
    assert response.status_code==200,response.text
    post(client, '/events', {'values':form(),'publish':True}, 422)
    admin(app, client)
    patch(client, '/admin/options/categories/CAT-006', dict(name='戶外散步',active=True))
    app.state.db.migrate()
    assert scalar(app,"SELECT name FROM category WHERE category_id='CAT-006'") == '戶外散步'
    assert scalar(app,"SELECT COUNT(*) FROM category WHERE name='戶外'") == 0
    patch(client, '/admin/options/categories/CAT-006', dict(name='戶外',active=True))


@pytest.mark.parametrize('phase',['DRAFT','SCHEDULED','OPEN','CLOSED','CHECKIN_OPEN','ONGOING'])
def test_independent_reopen_restores_original_phase_and_preserves_owner_history(app, client, phase):
    eid=prepared(app, client)
    at=now()
    start=at+timedelta(days=2)
    opening=at-timedelta(days=1)
    deadline=start-timedelta(hours=2)
    if phase=='SCHEDULED': opening=at+timedelta(hours=1)
    if phase=='CLOSED': deadline=at-timedelta(hours=1)
    if phase=='CHECKIN_OPEN': start=at+timedelta(minutes=15); deadline=at-timedelta(hours=2)
    if phase=='ONGOING': start=at-timedelta(minutes=15); deadline=at-timedelta(hours=2)
    with app.state.db.engine.begin() as conn:
        conn.execute(text('UPDATE event SET start_at=:start,end_at=:end,registration_start_at=:opening,registration_end_at=:deadline WHERE event_id=:id'),
                     dict(id=eid,start=start,end=start+timedelta(hours=2),opening=opening,deadline=deadline))
        if phase=='DRAFT': conn.execute(text('UPDATE event SET published_at=NULL WHERE event_id=:id'), dict(id=eid))
    before=scalar(app,'SELECT start_at FROM event WHERE event_id=:id',id=eid)
    moved = accepted_transfer(app, client, eid)
    assert moved == {'id': eid, 'status': 'TAKEN_DOWN', 'ownerId': 'zoro'}
    assert scalar(app,"SELECT COUNT(*) FROM notification WHERE event_id=:id AND title='活動已重新開啟'",id=eid)==0
    result = reopen(client, eid)
    assert result == {'id': eid, 'status': phase, 'ownerId': 'zoro'}
    assert scalar(app,'SELECT created_by FROM event WHERE event_id=:id',id=eid)=='luffy'
    assert scalar(app,'SELECT start_at FROM event WHERE event_id=:id',id=eid)==before
    assert scalar(app,"SELECT account_status FROM user WHERE user_id='luffy'")=='SUSPENDED'
    assert scalar(app,'SELECT COUNT(*) FROM event_organizer WHERE event_id=:id AND removed_at IS NULL',id=eid)==0
    assert scalar(app,'SELECT COUNT(*) FROM ownership_transfer WHERE event_id=:id',id=eid)==1
    assert scalar(app,"SELECT COUNT(*) FROM notification WHERE event_id=:id AND title='活動已重新開啟' AND user_id='zoro'",id=eid)==1
    assert scalar(app,"SELECT COUNT(*) FROM notification WHERE event_id=:id AND title='活動已重新開啟' AND user_id='luffy'",id=eid)==0


def test_reopen_failure_rollback_audit_and_race(app, client, monkeypatch):
    eid = prepared(app, client)
    reopen(client, eid, expected=409)
    accepted_transfer(app, client, eid)
    reopen_path = f"/api/admin/events/{eid}/reopen"
    version = post(client, "/admin/events/lookup", {"reference": eid})["version"]
    values = {**VALUES, "resolution": "REASON_RESOLVED", "version": version}

    def fail(*args, **kwargs):
        raise RuntimeError("injected notification failure")

    with monkeypatch.context() as patches:
        patches.setattr(app.state.service, "notify", fail)
        with pytest.raises(RuntimeError, match="injected notification failure"):
            client.post(reopen_path, json=values)

    assert scalar(app, "SELECT status FROM event WHERE event_id=:id", id=eid) == "TAKEN_DOWN"
    assert scalar(app, "SELECT owner_id FROM event WHERE event_id=:id", id=eid) == "zoro"
    assert scalar(app, "SELECT COUNT(*) FROM ownership_transfer WHERE event_id=:id", id=eid) == 1
    assert scalar(app, "SELECT COUNT(*) FROM notification WHERE event_id=:id AND title='活動已重新開啟'", id=eid) == 0
    assert scalar(app, "SELECT COUNT(*) FROM audit_log WHERE target_id=:id AND action='REOPEN_EVENT' AND outcome='FAILED'", id=eid) == 2

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: client.post(reopen_path, json=values).status_code, range(2)))
    assert sorted(results) == [200, 409]
    assert scalar(app, "SELECT COUNT(*) FROM ownership_transfer WHERE event_id=:id", id=eid) == 1
    assert scalar(app, "SELECT COUNT(*) FROM audit_log WHERE target_id=:id AND action='REOPEN_EVENT' AND outcome='SUCCESS'", id=eid) == 1


def test_handling_note_migration_and_audit_failure_rollback(app, client, monkeypatch):
    eid=create_event(client); case=report(client,eid); admin(app,client)
    assert app.state.db.engine.url.database.startswith('joinpal_test_')
    with app.state.db.engine.begin() as conn: conn.execute(text('ALTER TABLE report DROP COLUMN handling_note'))
    app.state.db.migrate()
    patch(client,f'/admin/reports/{case}',dict(status='IN_PROGRESS',note='保留說明'))
    app.state.db.migrate()
    assert scalar(app,'SELECT handling_note FROM report WHERE report_id=:id',id=case)=='保留說明'
    service=app.state.service; token=client.cookies.get('joinpal_session')
    def fail(*args,**kwargs): raise RuntimeError('audit unavailable')
    monkeypatch.setattr(service,'governance_audit',fail)
    with pytest.raises(RuntimeError): service.handle_report(token,case,ReportDecision(status='CLOSED',result='SUBSTANTIATED',note='判定'))
    assert scalar(app,'SELECT status FROM report WHERE report_id=:id',id=case)=='IN_PROGRESS'
    name='回滾'+uuid.uuid4().hex[:10]
    with pytest.raises(RuntimeError): service.save_option(token,'categories',OptionInput(name=name))
    assert scalar(app,'SELECT COUNT(*) FROM category WHERE name=:name',name=name)==0


@pytest.mark.parametrize('invalid', ['inactive', 'unverified', 'not_cohost', 'registration', 'checkin', 'offer'])
def test_nomination_rejects_ineligible_candidate(app, client, invalid):
    eid=prepared(app,client)
    with app.state.db.engine.begin() as conn:
        if invalid=='inactive': conn.execute(text("UPDATE user SET account_status='SUSPENDED' WHERE user_id='zoro'"))
        if invalid=='unverified': conn.execute(text("UPDATE user SET email_verified_at=NULL WHERE user_id='zoro'"))
        if invalid in ('registration','checkin','offer'):
            rid=str(uuid.uuid4())
            conn.execute(text("INSERT INTO registration (registration_id,event_id,user_id,status,registered_at) VALUES (:rid,:eid,'zoro',:status,NOW())"),dict(rid=rid,eid=eid,status='APPROVED' if invalid=='registration' else 'CANCELLED'))
            if invalid=='checkin': conn.execute(text("INSERT INTO check_in (checkin_id,registration_id,operator_id,method,checked_at) VALUES (:id,:rid,'zoro','SELF',NOW())"),dict(id=str(uuid.uuid4()),rid=rid))
            if invalid=='offer': conn.execute(text("INSERT INTO waitlist_offer (offer_id,event_id,invitee_id,registration_id,offer_type,status,issued_at,expires_at) VALUES (:id,:eid,'zoro',:rid,'WAITLIST','OFFERED',NOW(),:expires)"),dict(id=str(uuid.uuid4()),eid=eid,rid=rid,expires=now()+timedelta(hours=1)))
    candidate = 'sanji' if invalid == 'not_cohost' else 'zoro'
    lookup = post(client, '/admin/events/lookup', {'reference': eid})
    assert lookup['hasCohosts']
    assert not any(item['id'] == candidate for item in lookup['successors'])
    nominate(client, eid, candidate, expected=409)
    assert scalar(app, 'SELECT owner_id FROM event WHERE event_id=:id', id=eid) == 'luffy'
    assert not post(client, '/admin/events/lookup', {'reference': eid})['nominations']


def notification_recipients(app, event_id, title):
    with app.state.db.engine.connect() as conn:
        return conn.execute(text("SELECT user_id,body FROM notification WHERE event_id=:id AND title=:title"),
                            {"id": event_id, "title": title}).all()


def test_only_nominee_can_respond_and_transfer_of_live_restricted_event_preserves_status(app, client):
    eid = create_invite_event(client)
    admin(app, client)
    result = post(client, '/admin/events/lookup', {'reference': eid})
    assert not result['hasCohosts']
    assert 'zoro' in {member['id'] for member in result['successors']}
    nominate(client, eid, 'zoro', expected=409)  # A suspension basis requires a suspended Owner.
    nomination_id = nominate(client, eid, 'zoro', 'OWNER_CONSENT')['id']
    transfer(client, eid, nomination_id, expected=409)
    assert not notification_recipients(app, eid, '主辦權已移轉')
    assert scalar(app, "SELECT COUNT(*) FROM notification WHERE source_event_key=:source AND title='主辦接任提名' AND user_id='zoro' AND event_id IS NULL",
                  source=f'ownership-nomination:{nomination_id}') == 1
    assert scalar(app, "SELECT COUNT(*) FROM notification WHERE source_event_key=:source", source=f'ownership-nomination:{nomination_id}') == 1

    response_path = f'/ownership-nominations/{nomination_id}/respond'
    login(client, 'sanji')
    assert nomination_id not in {entry['id'] for entry in client.get('/api/ownership-nominations').json()['nominations']}
    post(client, response_path, {'accept': True}, 404)
    transfer(client, eid, nomination_id, expected=403)
    login(client, 'zoro')
    nomination = next(item for item in client.get('/api/ownership-nominations').json()['nominations']
                      if item['id'] == nomination_id)
    assert set(nomination) == {'id', 'eventId', 'title', 'status', 'createdAt', 'respondedAt'}
    assert nomination['status'] == 'PENDING'
    assert eid not in {event['id'] for event in client.get('/api/state').json()['events']}
    assert post(client, response_path, {'accept': False})['status'] == 'DECLINED'
    post(client, response_path, {'accept': True}, 409)

    admin(app, client)
    transfer(client, eid, nomination_id, expected=409)
    reopen(client, eid, expected=409)
    assert scalar(app, 'SELECT owner_id FROM event WHERE event_id=:id', id=eid) == 'luffy'

    status = post(client, '/admin/events/lookup', {'reference': eid})['status']
    moved = accepted_transfer(app, client, eid, 'zoro', 'OWNER_CONSENT')
    assert moved == {'id': eid, 'status': status, 'ownerId': 'zoro'}
    assert scalar(app, 'SELECT created_by FROM event WHERE event_id=:id', id=eid) == 'luffy'
    assert sorted(row.user_id for row in notification_recipients(app, eid, '主辦權已移轉')) == ['luffy', 'zoro']
    assert not notification_recipients(app, eid, '活動已重新開啟')


def test_transfer_revalidates_the_accepted_nominee_and_current_cohosts(app, client):
    eid = create_event(client)
    admin(app, client)
    nomination_id = nominate(client, eid, 'zoro', 'OWNER_CONSENT')['id']
    login(client, 'zoro')
    post(client, f'/ownership-nominations/{nomination_id}/respond', {'accept': True})
    cohost(app, eid, 'sanji')
    admin(app, client)
    transfer(client, eid, nomination_id, expected=409)
    assert scalar(app, "SELECT owner_id FROM event WHERE event_id=:id", id=eid) == 'luffy'
    assert scalar(app, 'SELECT COUNT(*) FROM ownership_transfer WHERE event_id=:id', id=eid) == 0
    assert not notification_recipients(app, eid, '主辦權已移轉')


def test_transfer_rejects_accepted_candidate_who_later_registers(app, client):
    eid = create_event(client)
    admin(app, client)
    nomination_id = nominate(client, eid, 'zoro', 'OWNER_CONSENT')['id']
    login(client, 'zoro')
    post(client, f'/ownership-nominations/{nomination_id}/respond', {'accept': True})
    registration = post(client, f'/events/{eid}/registrations', expected=201)
    assert registration['status'] == 'APPROVED'

    admin(app, client)
    transfer(client, eid, nomination_id, expected=409)
    assert scalar(app, 'SELECT owner_id FROM event WHERE event_id=:id', id=eid) == 'luffy'
    assert scalar(app, 'SELECT status FROM registration WHERE registration_id=:id', id=registration['id']) == 'APPROVED'
    assert not notification_recipients(app, eid, '主辦權已移轉')


def test_expired_suspension_basis_requires_new_nomination_and_candidate_consent(app, client):
    eid = prepared(app, client)
    expired_id = nominate(client, eid)['id']
    login(client, 'zoro')
    post(client, f'/ownership-nominations/{expired_id}/respond', {'accept': True})
    admin(app, client)
    post(client, '/admin/members/luffy/restore', VALUES)
    transfer(client, eid, expired_id, expected=409)

    renewed_id = nominate(client, eid, 'zoro', 'OWNER_CONSENT')['id']
    assert renewed_id != expired_id
    transfer(client, eid, renewed_id, expected=409)
    login(client, 'zoro')
    nominations = {item['id']: item['status'] for item in client.get('/api/ownership-nominations').json()['nominations']}
    assert nominations[expired_id] == 'SUPERSEDED'
    assert nominations[renewed_id] == 'PENDING'
    post(client, f'/ownership-nominations/{renewed_id}/respond', {'accept': True})
    admin(app, client)
    assert transfer(client, eid, renewed_id) == {'id': eid, 'status': 'TAKEN_DOWN', 'ownerId': 'zoro'}


def test_transfer_notification_failure_rolls_back_and_concurrent_confirm_commits_once(app, client, monkeypatch):
    eid = create_event(client)
    cohost(app, eid)
    admin(app, client)
    nomination_id = nominate(client, eid, 'zoro', 'OWNER_CONSENT')['id']
    login(client, 'zoro')
    post(client, f'/ownership-nominations/{nomination_id}/respond', {'accept': True})
    admin(app, client)
    transfer_path = f"/api/admin/events/{eid}/transfer"
    values = {"nominationId": nomination_id, "confirmed": True}

    def fail(*args, **kwargs):
        raise RuntimeError("injected notification failure")

    with monkeypatch.context() as patches:
        patches.setattr(app.state.service, "notify", fail)
        with pytest.raises(RuntimeError, match="injected notification failure"):
            client.post(transfer_path, json=values)
    assert scalar(app, 'SELECT owner_id FROM event WHERE event_id=:id', id=eid) == 'luffy'
    assert scalar(app, 'SELECT COUNT(*) FROM ownership_transfer WHERE event_id=:id', id=eid) == 0
    assert scalar(app, 'SELECT COUNT(*) FROM event_organizer WHERE event_id=:id AND removed_at IS NULL', id=eid) == 1
    assert not notification_recipients(app, eid, '主辦權已移轉')

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: client.post(transfer_path, json=values).status_code, range(2)))
    assert sorted(results) == [200, 409]
    assert scalar(app, 'SELECT COUNT(*) FROM ownership_transfer WHERE event_id=:id', id=eid) == 1
    with app.state.db.engine.connect() as conn:
        audit = conn.execute(text("""
            SELECT before_state, after_state FROM audit_log
            WHERE target_id=:id AND action='TRANSFER_OWNER' AND outcome='SUCCESS'
        """), {'id': eid}).one()
    assert json.loads(audit.before_state)['ownerId'] == 'luffy'
    after = json.loads(audit.after_state)
    assert (after['ownerId'], after['basis'], after['reason']) == ('zoro', 'OWNER_CONSENT', VALUES['reason'])


def test_reopen_with_current_owner_after_incorrect_takedown_keeps_valid_registration(app, client):
    eid = create_event(client)
    login(client, 'zoro')
    registration_id = post(client, f'/events/{eid}/registrations', expected=201)['id']
    before = next(row for row in client.get('/api/state').json()['registrations'] if row['id'] == registration_id)
    admin(app, client)
    post(client, f'/admin/events/{eid}/takedown', VALUES)
    post(client, f'/admin/events/{eid}/reopen', VALUES, 422)
    assert scalar(app, 'SELECT status FROM event WHERE event_id=:id', id=eid) == 'TAKEN_DOWN'
    assert reopen(client, eid, resolution='ORIGINAL_DECISION_INCORRECT') == {'id': eid, 'status': 'OPEN', 'ownerId': 'luffy'}
    assert scalar(app, 'SELECT status FROM registration WHERE registration_id=:id', id=registration_id) == 'APPROVED'
    assert scalar(app, 'SELECT COUNT(*) FROM ownership_transfer WHERE event_id=:id', id=eid) == 0
    recipients = notification_recipients(app, eid, '活動已重新開啟')
    assert sorted(row.user_id for row in recipients) == ['luffy', 'zoro']
    assert all('停權' not in row.body and VALUES['reason'] not in row.body for row in recipients)
    with app.state.db.engine.connect() as conn:
        audit = conn.execute(text("""
            SELECT before_state, after_state FROM audit_log
            WHERE target_id=:id AND action='REOPEN_EVENT' AND outcome='SUCCESS'
        """), {'id': eid}).one()
    assert json.loads(audit.before_state)['status'] == 'TAKEN_DOWN'
    assert json.loads(audit.after_state) == {
        'status': 'OPEN', 'ownerId': 'luffy', 'resolution': 'ORIGINAL_DECISION_INCORRECT', 'reason': VALUES['reason'],
    }
    login(client, 'zoro')
    state = client.get('/api/state').json()
    assert eid in {event['id'] for event in state['events']}
    assert [row for row in state['registrations'] if row['eventId'] == eid] == [before]


def test_reopen_rejects_stale_confirmation_for_a_new_takedown(app, client):
    eid = create_event(client)
    admin(app, client)
    post(client, f'/admin/events/{eid}/takedown', VALUES)
    first = post(client, '/admin/events/lookup', {'reference': eid})
    assert first['takedownExplanation'] == VALUES['reason']

    reopen(client, eid, version=first['version'])
    post(client, f'/admin/events/{eid}/takedown', {**VALUES, 'reason': '新的下架依據'})
    latest = post(client, '/admin/events/lookup', {'reference': eid})
    assert latest['takedownExplanation'] == '新的下架依據'
    assert latest['version'] > first['version']

    reopen(client, eid, expected=409, version=first['version'])
    assert scalar(app, 'SELECT status FROM event WHERE event_id=:id', id=eid) == 'TAKEN_DOWN'
    assert len(notification_recipients(app, eid, '活動已重新開啟')) == 1


def test_removing_takedown_does_not_reactivate_cancelled_event(app, client):
    eid = create_event(client)
    post(client, f'/events/{eid}/cancel', {'reason': '主辦已取消', 'confirmed': True})
    admin(app, client)
    post(client, f'/admin/events/{eid}/takedown', VALUES)
    assert reopen(client, eid) == {'id': eid, 'status': 'CANCELLED', 'ownerId': 'luffy'}
    assert scalar(app, 'SELECT status FROM event WHERE event_id=:id', id=eid) == 'CANCELLED'
    assert not notification_recipients(app, eid, '活動已重新開啟')
    assert [row.user_id for row in notification_recipients(app, eid, '活動下架處置已解除')] == ['luffy']


def test_reopen_rejects_when_approved_and_reserved_seats_exceed_capacity(app, client):
    eid = create_event(client, capacity=1)
    login(client, 'zoro')
    registration = post(client, f'/events/{eid}/registrations', expected=201)
    offer_id = str(uuid.uuid4())
    with app.state.db.engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO waitlist_offer
                (offer_id, event_id, invitee_id, offer_type, status, issued_at, expires_at)
            VALUES (:offer_id, :eid, 'sanji', 'MANUAL_JOIN', 'OFFERED', NOW(), :expires)
        """), dict(offer_id=offer_id, eid=eid, expires=now() + timedelta(hours=1)))
    admin(app, client)
    post(client, f'/admin/events/{eid}/takedown', VALUES)

    reopen(client, eid, expected=409)
    assert scalar(app, 'SELECT status FROM event WHERE event_id=:id', id=eid) == 'TAKEN_DOWN'
    assert scalar(app, 'SELECT status FROM registration WHERE registration_id=:id', id=registration['id']) == 'APPROVED'
    assert scalar(app, 'SELECT status FROM waitlist_offer WHERE offer_id=:id', id=offer_id) == 'OFFERED'
    assert not notification_recipients(app, eid, '活動已重新開啟')


def test_reopen_rejects_at_original_end_and_keeps_successful_transfer(app, client, monkeypatch):
    eid = prepared(app, client)
    accepted_transfer(app, client, eid)
    at = now()
    with app.state.db.engine.begin() as conn:
        conn.execute(text('UPDATE event SET start_at=DATE_SUB(:at,INTERVAL 1 HOUR),end_at=:at,'
                          'registration_start_at=DATE_SUB(:at,INTERVAL 2 DAY),'
                          'registration_end_at=DATE_SUB(:at,INTERVAL 3 HOUR) WHERE event_id=:id'), {'at': at, 'id': eid})
    # Exercise equality in the real reopen transaction, independent of HTTP scheduling.
    monkeypatch.setattr("app.governance.now", lambda: at)
    assert reopen(client, eid, expected=409)["message"] == "活動已到原訂結束時間，不能復開"
    assert scalar(app, 'SELECT owner_id FROM event WHERE event_id=:id', id=eid) == 'zoro'
    assert scalar(app, 'SELECT status FROM event WHERE event_id=:id', id=eid) == 'TAKEN_DOWN'
    assert sorted(row.user_id for row in notification_recipients(app, eid, '主辦權已移轉')) == ['luffy', 'zoro']
    assert not notification_recipients(app, eid, '活動已重新開啟')


def test_successor_permissions_and_early_close_preserved(app,client):
    values = form()
    login(client)
    eid = post(client, '/events', {'values': values, 'publish': True}, 201)['id']
    cohost(app,eid)
    post(client,f'/events/{eid}/close-registration',{'confirmed':True})
    admin(app,client)
    post(client,'/admin/members/luffy/prepare-suspension',VALUES)
    post(client,'/admin/members/luffy/suspend',VALUES)
    accepted_transfer(app, client, eid)
    reopen(client, eid)
    assert scalar(app,'SELECT status FROM event WHERE event_id=:id',id=eid)=='CLOSED'
    login(client,'zoro')
    edited = {**values, 'title': '接任後合法編輯'}
    response=client.put(f'/api/events/{eid}',json={'values':edited,'publish':False})
    assert response.status_code==200,response.text
    post(client,f'/events/{eid}/close-registration',{'confirmed':True},403)
    post(client,f'/events/{eid}/invitations',{'userId':'sanji'},403)
    post(client,f'/events/{eid}/repeat',expected=201)
    post(client,f'/events/{eid}/cancel',{'reason':'合法取消','confirmed':True})


def test_reopen_settles_expired_offers_without_reviving_qualifications(app, client, monkeypatch):
    eid=create_event(client,capacity=1); cohost(app,eid)
    login(client,'sanji'); rid=post(client,f'/events/{eid}/registrations',expected=201)['id']
    expires_at = now() + timedelta(hours=1)
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE registration SET status='WAITLISTED' WHERE registration_id=:id"),dict(id=rid))
        conn.execute(text("INSERT INTO waitlist_offer (offer_id,event_id,invitee_id,registration_id,offer_type,status,issued_at,expires_at) VALUES (:id,:eid,'sanji',:rid,'WAITLIST','OFFERED',:issued,:expires)"),
                     dict(id=str(uuid.uuid4()), eid=eid, rid=rid, issued=expires_at-timedelta(hours=12), expires=expires_at))
    admin(app,client); post(client,'/admin/members/luffy/prepare-suspension',VALUES); post(client,'/admin/members/luffy/suspend',VALUES)
    accepted_transfer(app, client, eid)
    assert scalar(app, "SELECT status FROM waitlist_offer WHERE registration_id=:id", id=rid) == "OFFERED"
    # Only the reopen decision sees the deadline; the background sweep still sees a future offer.
    monkeypatch.setattr("app.governance.now", lambda: expires_at)
    reopen(client, eid)
    assert scalar(app,'SELECT status FROM registration WHERE registration_id=:id',id=rid)=='CANCELLED'
    assert scalar(app,'SELECT closed_result FROM registration WHERE registration_id=:id',id=rid)=='OFFER_EXPIRED'
    assert scalar(app, "SELECT resolved_at FROM waitlist_offer WHERE registration_id=:id", id=rid) == expires_at
    assert scalar(app,"SELECT COUNT(*) FROM waitlist_offer WHERE event_id=:id AND status='OFFERED'",id=eid)==0
    assert scalar(app,"SELECT COUNT(*) FROM notification WHERE event_id=:id AND user_id='sanji' AND title='活動已重新開啟'",id=eid)==0


def test_review_audit_failure_and_reason_disable_rollback(app,client,monkeypatch):
    eid,review_id=review(app,client)
    admin(app,client)
    reason_id=post(client,'/admin/options/reasons',dict(name='單次原因'+uuid.uuid4().hex[:6],targets=['REVIEW']),201)['id']
    patch(client,f'/admin/options/reasons/{reason_id}',dict(name='停用原因'+uuid.uuid4().hex[:6],targets=['REVIEW'],active=False))
    post(client,'/reports',dict(reviewId=review_id,reasonId=reason_id,explanation='不可新選停用原因'),422)
    service=app.state.service;token=client.cookies.get('joinpal_session')
    def fail(*args,**kwargs): raise RuntimeError('audit unavailable')
    monkeypatch.setattr(service,'governance_audit',fail)
    with pytest.raises(RuntimeError): service.remove_review(token,review_id,GovernanceInput(**VALUES))
    assert scalar(app,'SELECT delete_source FROM review WHERE review_id=:id',id=review_id)=='NONE'


def test_successor_cannot_extend_deadline_or_delete_inherited_draft(app,client):
    eid=prepared(app,client)
    with app.state.db.engine.begin() as conn:
        conn.execute(text('UPDATE event SET registration_end_at=DATE_SUB(registration_end_at,INTERVAL 30 MINUTE) WHERE event_id=:id'),dict(id=eid))
    accepted_transfer(app, client, eid)
    reopen(client, eid)
    login(client,'zoro')
    values=form()
    values['regEndAt']=(now()+timedelta(days=10)).replace(hour=7,minute=30,second=0).strftime('%Y-%m-%dT%H:%M')
    response=client.put(f'/api/events/{eid}',json={'values':values,'publish':False})
    assert response.status_code==400,response.text
    with app.state.db.engine.begin() as conn: conn.execute(text("UPDATE event SET published_at=NULL,status='DRAFT' WHERE event_id=:id"),dict(id=eid))
    post(client,f'/events/{eid}/delete-draft',{'confirmed':True},403)


def test_admin_workspace_lists_reviews_events_members_and_audit(app, client):
    for path in ('/api/admin/events', '/api/admin/members', '/api/admin/audit'):
        post(client, '/auth/logout')
        assert client.get(path).status_code == 401
        login(client, 'luffy')
        assert client.get(path).status_code == 403

    eid, review_id = review(app, client)
    admin(app, client)

    before_reports = client.get('/api/admin/reports')
    assert before_reports.status_code == 200, before_reports.text
    before_body = before_reports.json()
    assert any(r['id'] == review_id and r['eventId'] == eid and r['rating'] == 5 and r['text'] == '活動心得' for r in before_body['activeReviews'])
    assert all(r['id'] != review_id for r in before_body['deletedReviews'])

    post(client, f'/admin/reviews/{review_id}/remove', {**VALUES, 'confirmed': True})

    after_reports = client.get('/api/admin/reports')
    assert after_reports.status_code == 200, after_reports.text
    after_body = after_reports.json()
    assert all(r['id'] != review_id for r in after_body['activeReviews'])
    deleted = next(r for r in after_body['deletedReviews'] if r['id'] == review_id)
    assert deleted['deleteSource'] == 'ADMIN'
    assert deleted['deleteReason'] == VALUES['reason']
    assert deleted['deletedAt'] is not None

    events_res = client.get('/api/admin/events')
    assert events_res.status_code == 200, events_res.text
    event_item = next(e for e in events_res.json()['events'] if e['id'] == eid)
    assert {'id', 'title', 'ownerId', 'status', 'published', 'endAt', 'ownerNickname', 'takedownReason'} <= set(event_item)

    members_res = client.get('/api/admin/members')
    assert members_res.status_code == 200, members_res.text
    members = members_res.json()['members']
    assert any(m['id'] == 'luffy' for m in members)
    for member in members:
        assert {'id', 'nickname', 'email', 'status', 'verified', 'role', 'gender', 'birthday'} <= set(member)
        assert 'password_hash' not in member and 'passwordHash' not in member

    audit_res = client.get('/api/admin/audit')
    assert audit_res.status_code == 200, audit_res.text
    logs = audit_res.json()['logs']
    entry = next(l for l in logs if l['targetType'] == 'REVIEW' and l['targetId'] == review_id and l['action'] == 'REMOVE_REVIEW')
    assert entry['outcome'] == 'SUCCESS'
    assert entry['summary'] == VALUES['reason']
    assert entry['occurredAt'] is not None


