"""FR-068/073 repairs; FR-019 implementation and tests are deliberately untouched."""
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import pytest
from sqlalchemy import text, select
from app.domain import now, Problem
from app.cohosts import CohostInput
from test_api import app, client, fresh_rate_limits, post, login, create_event, form
from test_governance import accepted_transfer, admin, reopen, VALUES


@pytest.fixture(autouse=True)
def accounts(app):
    with app.state.db.engine.begin() as conn:
        conn.execute(text("UPDATE user SET account_status='ACTIVE',platform_role='USER',email_verified_at=NOW() WHERE user_id IN ('luffy','zoro','nami','sanji')"))


def rows(app, query, **params):
    with app.state.db.engine.connect() as conn:
        return conn.execute(text(query), params).mappings().all()


def team(app, eid):
    return rows(app, 'SELECT * FROM event_organizer WHERE event_id=:id AND removed_at IS NULL', id=eid)


def appoint(client, eid, who, expected=201, **extra):
    return post(client, f'/events/{eid}/cohosts', dict(userId=who, confirmed=True, **extra), expected)


def remove(client, eid, who, expected=200):
    return post(client, f'/events/{eid}/cohosts/{who}/remove', {'confirmed': True}, expected)


def logs(app, eid, action):
    return rows(app, 'SELECT * FROM audit_log WHERE target_id=:id AND action=:action', id=eid, action=action)


@pytest.mark.parametrize('status', ['APPROVED', 'PENDING', 'WAITLISTED'])
def test_free_cancel_exactly_one_audit_for_each_active_state(app, client, status):
    eid=create_event(client, mode='MANUAL' if status=='PENDING' else 'AUTO', capacity=1)
    if status=='WAITLISTED':
        login(client,'nami');post(client,f'/events/{eid}/registrations',expected=201)
    login(client,'zoro');rid=post(client,f'/events/{eid}/registrations',expected=201)['id']
    assert rows(app,'SELECT status FROM registration WHERE registration_id=:id',id=rid)[0]['status']==status
    post(client,f'/registrations/{rid}/cancel',{'confirmed':False},422)
    login(client,'sanji');post(client,f'/registrations/{rid}/cancel',{'confirmed':True},404)
    assert not logs(app,eid,'SELF_CANCEL_REGISTRATION')
    login(client,'zoro');post(client,f'/registrations/{rid}/cancel',{'confirmed':True})
    post(client,f'/registrations/{rid}/cancel',{'confirmed':True},409)
    audit=logs(app,eid,'SELF_CANCEL_REGISTRATION');assert len(audit)==1
    assert audit[0]['actor_id']=='zoro' and audit[0]['occurred_at'] and audit[0]['outcome']=='SUCCESS'
    after=json.loads(audit[0]['after_state']) if isinstance(audit[0]['after_state'],str) else audit[0]['after_state']
    assert after==dict(registrationId=rid,status='CANCELLED',closedResult='SELF_CANCELLED',reason='參與者自行取消報名')
    before=json.loads(audit[0]['before_state'])
    assert before==dict(registrationId=rid,status=status)


def test_free_cancel_audit_failure_rolls_back_registration_notifications_and_offer(app,client,monkeypatch):
    eid=create_event(client,capacity=1)
    login(client,'zoro');rid=post(client,f'/events/{eid}/registrations',expected=201)['id']
    login(client,'nami');post(client,f'/events/{eid}/registrations',expected=201)
    login(client,'zoro')
    before=rows(app,'SELECT * FROM notification WHERE event_id=:id',id=eid)
    original=app.state.service.governance_audit
    def fail(conn,user,kind,event_id,action,*args,**kwargs):
        if action=='SELF_CANCEL_REGISTRATION':raise RuntimeError('test audit failure')
        return original(conn,user,kind,event_id,action,*args,**kwargs)
    monkeypatch.setattr(app.state.service,'governance_audit',fail)
    with pytest.raises(RuntimeError,match='test audit failure'):
        client.post(f'/api/registrations/{rid}/cancel',json={'confirmed':True})
    assert rows(app,'SELECT status,closed_result FROM registration WHERE registration_id=:id',id=rid)[0]==dict(status='APPROVED',closed_result=None)
    assert rows(app,'SELECT * FROM notification WHERE event_id=:id',id=eid)==before
    assert not rows(app,'SELECT * FROM waitlist_offer WHERE event_id=:id',id=eid)
    assert not logs(app,eid,'SELF_CANCEL_REGISTRATION')


def test_parallel_free_cancellation_has_one_audit(app,client):
    eid=create_event(client);login(client,'zoro');rid=post(client,f'/events/{eid}/registrations',expected=201)['id']
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes=list(pool.map(lambda _:client.post(f'/api/registrations/{rid}/cancel',json={'confirmed':True}).status_code,range(2)))
    assert sorted(codes)==[200,409] and len(logs(app,eid,'SELF_CANCEL_REGISTRATION'))==1


def test_successor_can_appoint_and_remove_with_history_and_restricted_projection(app,client):
    eid=create_event(client)
    preview=post(client,f'/events/{eid}/cohosts/preview',{'reference':' ZORO@EXAMPLE.COM '})
    assert preview==dict(id='zoro',nickname='索隆')
    appoint(client,eid,'zoro')
    admin(app,client);post(client,'/admin/members/luffy/prepare-suspension',VALUES);post(client,'/admin/members/luffy/suspend',VALUES)
    accepted_transfer(app, client, eid)
    reopen(client, eid)
    login(client,'zoro');appoint(client,eid,'sanji')
    data=client.get(f'/api/events/{eid}/cohosts').json()
    assert data==dict(ownerId='zoro',members=[dict(id='sanji',nickname='香吉士')])
    remove(client,eid,'sanji')
    assert not team(app,eid)
    assert rows(app,'SELECT removed_at FROM event_organizer WHERE event_id=:id AND user_id="sanji"',id=eid)[0]['removed_at']
    assert not rows(app,'SELECT * FROM registration WHERE event_id=:id AND user_id="sanji"',id=eid)
    assert rows(app,'SELECT created_by,owner_id FROM event WHERE event_id=:id',id=eid)[0]==dict(created_by='luffy',owner_id='zoro')
    appoint(client,eid,'sanji')
    assert len(rows(app,'SELECT * FROM event_organizer WHERE event_id=:id AND user_id="sanji"',id=eid))==2
    assert len(logs(app,eid,'APPOINT_COHOST'))==3 and len(logs(app,eid,'REMOVE_COHOST'))==1


def test_nonowners_private_lookup_and_strict_confirmation(app,client):
    login(client);values={**form(),'visibility':'PRIVATE_ROOM','roomCode':'817269'}
    eid=post(client,'/events',{'values':values,'publish':True},201)['id']
    appoint(client,eid,'zoro')
    login(client,'zoro');assert client.get(f'/api/events/{eid}/cohosts').status_code==403
    login(client,'sanji');assert client.get(f'/api/events/{eid}/cohosts').status_code==404
    for route,body in [(f'/events/{eid}/cohosts/preview',{'reference':'sanji'}),(f'/events/{eid}/cohosts',{'userId':'sanji','confirmed':True}),(f'/events/{eid}/cohosts/zoro/remove',{'confirmed':True})]:
        login(client,'zoro');post(client,route,body,403)
        login(client,'sanji');post(client,route,body,404)
    admin(app,client);post(client,f'/events/{eid}/cohosts/preview',{'reference':'sanji'},404)
    login(client)
    post(client,f'/events/{eid}/cohosts',{'userId':'sanji','confirmed':False},422)
    post(client,f'/events/{eid}/cohosts',{'userId':'sanji','confirmed':True,'role':'ADMIN'},422)
    post(client,f'/events/{eid}/cohosts/zoro/remove',{'confirmed':False},422)
    remove(client,eid,'luffy',404)
    assert len(team(app,eid))==1


def test_duplicate_appointment_is_serialized_and_removal_revokes_authority(app,client):
    eid=create_event(client)
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes=list(pool.map(lambda _:client.post(f'/api/events/{eid}/cohosts',json=dict(userId='zoro',confirmed=True)).status_code,range(2)))
    assert sorted(codes)==[201,404] and len(team(app,eid))==1
    assert len(logs(app,eid,'APPOINT_COHOST'))==1
    login(client,'zoro');assert client.get(f'/api/events/{eid}/cohosts').status_code==403
    login(client);remove(client,eid,'zoro')
    login(client,'zoro');assert client.get(f'/api/events/{eid}/cohosts').status_code==404


@pytest.mark.parametrize('conflict',['owner','cohost','unverified','suspended','APPROVED','WAITLISTED','PENDING','checkin','offer'])
def test_ineligible_candidates_rejected_without_participation_changes(app,client,conflict):
    eid=create_event(client);target='zoro'
    if conflict=='owner':target='luffy'
    elif conflict=='cohost':appoint(client,eid,'zoro')
    elif conflict in ('unverified','suspended'):
        with app.state.db.engine.begin() as conn:
            conn.execute(text("UPDATE user SET email_verified_at=:verified,account_status=:status WHERE user_id='zoro'"),dict(verified=None if conflict=='unverified' else now(),status='SUSPENDED' if conflict=='suspended' else 'ACTIVE'))
    elif conflict=='offer':
        service=app.state.service
        with app.state.db.engine.begin() as conn:
            event=service.event_locked(conn,eid)
            service.issue_offer(conn,event,'zoro',None,'luffy','MANUAL_JOIN',now()+timedelta(hours=1))
    else:
        login(client,'zoro');rid=post(client,f'/events/{eid}/registrations',expected=201)['id'];login(client)
        with app.state.db.engine.begin() as conn:
            conn.execute(text('UPDATE registration SET status=:status WHERE registration_id=:id'),dict(status='CANCELLED' if conflict=='checkin' else conflict,id=rid))
            if conflict=='checkin':conn.execute(text("INSERT INTO check_in(checkin_id,registration_id,method,operator_id,checked_at) VALUES(:id,:reg,'MANUAL','luffy',NOW())"),dict(id=str(uuid.uuid4()),reg=rid))
    before=rows(app,'SELECT * FROM registration WHERE event_id=:id',id=eid)
    offers=rows(app,'SELECT * FROM waitlist_offer WHERE event_id=:id',id=eid)
    post(client,f'/events/{eid}/cohosts/preview',{'reference':target},404)
    appoint(client,eid,target,404)
    assert rows(app,'SELECT * FROM registration WHERE event_id=:id',id=eid)==before
    assert rows(app,'SELECT * FROM waitlist_offer WHERE event_id=:id',id=eid)==offers


@pytest.mark.parametrize('history',['CANCELLED','REJECTED'])
def test_only_cancelled_or_rejected_history_does_not_block_appointment(app,client,history):
    eid=create_event(client,mode='MANUAL');login(client,'zoro');rid=post(client,f'/events/{eid}/registrations',expected=201)['id']
    if history=='CANCELLED':post(client,f'/registrations/{rid}/cancel',{'confirmed':True})
    else:
        login(client);post(client,f'/registrations/{rid}/review',{'decision':'REJECTED','reason':'test'})
    login(client);appoint(client,eid,'zoro');remove(client,eid,'zoro')
    assert rows(app,'SELECT status FROM registration WHERE registration_id=:id',id=rid)[0]['status']==history


def new_members(app,count):
    result=[]
    with app.state.db.engine.begin() as conn:
        for _ in range(count):
            key=str(uuid.uuid4());result.append(key)
            conn.execute(text("INSERT INTO user(user_id,email,password_hash,real_name,display_name,gender,birth_date,email_verified_at) SELECT :id,:email,password_hash,'Test','Test','OTHER','2000-01-01',NOW() FROM user WHERE user_id='luffy'"),dict(id=key,email=key+'@example.com'))
    return result


def test_capacity_and_duplicate_races_are_serialized(app,client):
    eid=create_event(client);members=new_members(app,5)
    for member in members[:3]:appoint(client,eid,member)
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes=list(pool.map(lambda member:client.post(f'/api/events/{eid}/cohosts',json=dict(userId=member,confirmed=True)).status_code,members[3:]))
    assert sorted(codes)==[201,409] and len(team(app,eid))==4
    remove(client,eid,members[0]);appoint(client,eid,members[0]);assert len(team(app,eid))==4
    assert len(logs(app,eid,'APPOINT_COHOST'))==5


def test_appointment_and_registration_cannot_both_win(app,client):
    eid=create_event(client);owner_token=client.cookies.get('joinpal_session');login(client,'zoro');member_token=client.cookies.get('joinpal_session')
    service=app.state.service
    def attempt(kind):
        try:
            if kind=='cohost':service.appoint_cohost(owner_token,eid,CohostInput(userId='zoro',confirmed=True))
            else:service.apply(member_token,eid)
            return True
        except Problem:return False
    with ThreadPoolExecutor(max_workers=2) as pool:outcomes=list(pool.map(attempt,['cohost','registration']))
    assert sorted(outcomes)==[False,True]
    assert len(team(app,eid))+len(rows(app,"SELECT * FROM registration WHERE event_id=:id AND status IN ('PENDING','APPROVED','WAITLISTED')",id=eid))==1


def test_role_change_audit_failure_is_atomic(app,client,monkeypatch):
    eid=create_event(client);appoint(client,eid,'zoro')
    def fail(*args,**kwargs):raise RuntimeError('role audit failure')
    monkeypatch.setattr(app.state.service,'governance_audit',fail)
    with pytest.raises(RuntimeError,match='role audit failure'):client.post(f'/api/events/{eid}/cohosts',json=dict(userId='sanji',confirmed=True))
    assert {r['user_id'] for r in team(app,eid)}=={'zoro'}
    with pytest.raises(RuntimeError,match='role audit failure'):client.post(f'/api/events/{eid}/cohosts/zoro/remove',json={'confirmed':True})
    assert {r['user_id'] for r in team(app,eid)}=={'zoro'}


@pytest.mark.parametrize('state',['CHECKIN_OPEN','ONGOING','ENDED','CANCELLED','TAKEN_DOWN'])
def test_activity_state_rules_do_not_invent_a_checkin_lock(app,client,state):
    eid=create_event(client)
    delta={'CHECKIN_OPEN':timedelta(minutes=10),'ONGOING':timedelta(hours=-1),'ENDED':timedelta(hours=-3)}
    with app.state.db.engine.begin() as conn:
        if state in delta:
            start=now()+delta[state]
            conn.execute(text('UPDATE event SET start_at=:start,end_at=:end,registration_end_at=:deadline WHERE event_id=:id'),dict(start=start,end=start+timedelta(hours=2),deadline=start-timedelta(hours=2),id=eid))
        else:conn.execute(text('UPDATE event SET status=:status WHERE event_id=:id'),dict(status=state,id=eid))
    appoint(client,eid,'zoro',409 if state in ('CANCELLED','TAKEN_DOWN') else 201)
