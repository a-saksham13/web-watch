def test_create_monitor(client):
    response = client.post(
        "/monitors",
        json={
            "url": "https://example.com",
            "selector": "h1",
            "data_type": "text",
            "operator": "contains",
            "expected_value": "Example",
            "interval_minutes": 30,
            "email": "test@example.com",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["url"] == "https://example.com"
    assert data["operator"] == "contains"
    assert data["expected_value"] == "Example"


def test_create_exists_monitor(client):
    response = client.post(
        "/monitors",
        json={
            "url": "https://example.com",
            "selector": ".job",
            "data_type": "text",
            "operator": "exists",
            "expected_value": None,
            "interval_minutes": 60,
            "email": "test@example.com",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["operator"] == "exists"
    assert data["expected_value"] is None


def test_update_monitor(client):
    create_response = client.post(
        "/monitors",
        json={
            "url": "https://example.com",
            "selector": "h1",
            "data_type": "text",
            "operator": "contains",
            "expected_value": "Example",
            "interval_minutes": 30,
            "email": "test@example.com",
        },
    )

    assert create_response.status_code == 201

    monitor_id = create_response.json()["id"]

    response = client.patch(
        f"/monitors/{monitor_id}",
        json={
            "interval_minutes": 60,
            "email": "new@example.com",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["interval_minutes"] == 60
    assert data["email"] == "new@example.com"
    assert data["operator"] == "contains"


def test_update_rejects_invalid_rule(client):
    create_response = client.post(
        "/monitors",
        json={
            "url": "https://example.com",
            "selector": "h1",
            "data_type": "number",
            "operator": "less_than",
            "expected_value": "30000",
            "interval_minutes": 30,
            "email": "test@example.com",
        },
    )

    assert create_response.status_code == 201

    monitor_id = create_response.json()["id"]

    response = client.patch(
        f"/monitors/{monitor_id}",
        json={
            "operator": "contains",
        },
    )

    assert response.status_code == 400