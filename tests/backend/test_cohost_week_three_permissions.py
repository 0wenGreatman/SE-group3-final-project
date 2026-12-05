"""FR-021 role boundaries through existing appointment, editing and check-in APIs."""
from sqlalchemy import text

from app.cli import demo_time
from test_api import app, client, fresh_rate_limits, form, login, post
from test_cohost_audit import appoint, remove


def test_appointed_cohost_edits_and_checks_in_until_removed(app, client):
    login(client)
    values = form()
    event_id = post(client, '/events', {'values': values, 'publish': True}, 201)['id']
    appoint(client, event_id, 'sanji')

    login(client, 'zoro')
    registration_id = post(client, f'/events/{event_id}/registrations', expected=201)['id']
    login(client, 'sanji')
    update = {**values, 'location': '新集合地點'}
    response = client.put(f'/api/events/{event_id}', json={'values': update, 'publish': False})
    assert response.status_code == 200, response.text
    post(client, f'/events/{event_id}/cancel', {'reason': '共辦不能取消整場', 'confirmed': True}, 403)
    demo_time(app.state.db, app.state.settings, event_id, 'checkin')
    post(client, f'/registrations/{registration_id}/check-in')

    login(client)
    remove(client, event_id, 'sanji')
    login(client, 'sanji')
    post(client, f'/registrations/{registration_id}/check-in', expected=403)
    assert client.put(f'/api/events/{event_id}', json={'values': update, 'publish': False}).status_code == 403
    with app.state.db.engine.connect() as conn:
        actor = conn.scalar(text('SELECT operator_id FROM check_in WHERE registration_id=:id'), {'id': registration_id})
        assert actor == 'sanji'
