def test_workspace_create_and_list(client,auth_headers):
    created=client.post("/api/v1/workspaces",headers=auth_headers,json={"name":"Test Incident Workspace"})
    assert created.status_code==201
    workspace=created.json()
    assert workspace["process_type"]=="IT Incident Management"
    listed=client.get("/api/v1/workspaces",headers=auth_headers)
    assert listed.status_code==200
    assert any(x["id"]==workspace["id"] for x in listed.json())

def test_workspace_requires_auth(client):
    response=client.get("/api/v1/workspaces")
    assert response.status_code==401
