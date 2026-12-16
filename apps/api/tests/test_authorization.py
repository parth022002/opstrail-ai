from app.db.models import Membership, Workspace


def test_non_member_cannot_read_workspace_actions(client, auth_headers, db_session):
    workspace = Workspace(name="Other tenant", process_type="IT Incident Management", created_by="someone-else")
    db_session.add(workspace)
    db_session.flush()
    db_session.add(Membership(workspace_id=workspace.id, user_id="someone-else", role="owner"))
    db_session.commit()
    workspace_id = workspace.id

    response = client.get(f"/api/v1/workspaces/{workspace_id}/improvement-actions", headers=auth_headers)
    assert response.status_code == 404
