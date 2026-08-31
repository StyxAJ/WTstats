"""Battle log CRUD and the per-plane stats aggregate."""


def _log(plane_id, **overrides):
    payload = {"plane_id": plane_id, "kills": 2, "deaths": 1, "won": True}
    payload.update(overrides)
    return payload


# --------------------------------------------------------------------------
# CRUD
# --------------------------------------------------------------------------
def test_create_battle_log(client, make_plane):
    plane = make_plane()
    response = client.post("/battles/", json=_log(plane.id, notes="Good uptier"))
    assert response.status_code == 201
    body = response.json()
    assert body["plane_id"] == plane.id
    assert body["kills"] == 2
    assert body["notes"] == "Good uptier"
    # The server timestamps the sortie when the client does not.
    assert body["date"] is not None


def test_list_battle_logs(client, make_plane):
    plane = make_plane()
    client.post("/battles/", json=_log(plane.id))
    client.post("/battles/", json=_log(plane.id, kills=0, won=False))

    response = client.get("/battles/")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_list_battle_logs_filtered_by_plane(client, make_plane):
    p51 = make_plane(name="P-51D-5")
    bf109 = make_plane(name="Bf 109 F-4", nation="Germany", battle_rating=4.0)
    client.post("/battles/", json=_log(p51.id))
    client.post("/battles/", json=_log(bf109.id))

    body = client.get("/battles/", params={"plane_id": p51.id}).json()
    assert len(body) == 1
    assert body[0]["plane_id"] == p51.id


def test_get_battle_log(client, make_plane):
    plane = make_plane()
    created = client.post("/battles/", json=_log(plane.id)).json()

    response = client.get(f"/battles/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_update_battle_log(client, make_plane):
    plane = make_plane()
    created = client.post("/battles/", json=_log(plane.id)).json()

    response = client.put(f"/battles/{created['id']}", json={"kills": 5})
    assert response.status_code == 200
    assert response.json()["kills"] == 5
    # Partial update leaves the rest alone.
    assert response.json()["deaths"] == 1


def test_delete_battle_log(client, make_plane):
    plane = make_plane()
    created = client.post("/battles/", json=_log(plane.id)).json()

    assert client.delete(f"/battles/{created['id']}").status_code == 204
    assert client.get(f"/battles/{created['id']}").status_code == 404


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------
def test_log_against_unknown_plane_returns_404(client):
    response = client.post("/battles/", json=_log(9999))
    assert response.status_code == 404
    assert "9999" in response.json()["detail"]


def test_get_missing_battle_log_returns_404(client):
    assert client.get("/battles/9999").status_code == 404


def test_negative_kills_returns_422(client, make_plane):
    plane = make_plane()
    assert client.post("/battles/", json=_log(plane.id, kills=-1)).status_code == 422


def test_reassigning_a_log_to_an_unknown_plane_returns_404(client, make_plane):
    plane = make_plane()
    created = client.post("/battles/", json=_log(plane.id)).json()
    assert client.put(f"/battles/{created['id']}", json={"plane_id": 9999}).status_code == 404


# --------------------------------------------------------------------------
# Aggregate stats
# --------------------------------------------------------------------------
def test_plane_stats_aggregate(client, make_plane):
    plane = make_plane()
    client.post("/battles/", json=_log(plane.id, kills=3, deaths=1, won=True))
    client.post("/battles/", json=_log(plane.id, kills=1, deaths=1, won=False))
    client.post("/battles/", json=_log(plane.id, kills=2, deaths=2, won=True))

    body = client.get(f"/planes/{plane.id}/stats").json()
    assert body["battles"] == 3
    assert body["wins"] == 2
    assert body["losses"] == 1
    assert body["win_rate"] == 66.7
    assert body["kills"] == 6
    assert body["deaths"] == 4
    assert body["kd_ratio"] == 1.5
    assert body["avg_kills"] == 2.0


def test_plane_stats_with_no_battles_does_not_divide_by_zero(client, make_plane):
    plane = make_plane()
    response = client.get(f"/planes/{plane.id}/stats")
    assert response.status_code == 200
    body = response.json()
    assert body["battles"] == 0
    assert body["win_rate"] == 0.0
    assert body["kd_ratio"] == 0.0
    assert body["avg_kills"] == 0.0


def test_kd_ratio_with_zero_deaths_is_the_kill_count(client, make_plane):
    plane = make_plane()
    client.post("/battles/", json=_log(plane.id, kills=4, deaths=0, won=True))

    body = client.get(f"/planes/{plane.id}/stats").json()
    assert body["deaths"] == 0
    assert body["kd_ratio"] == 4.0


def test_stats_only_count_that_plane(client, make_plane):
    p51 = make_plane(name="P-51D-5")
    bf109 = make_plane(name="Bf 109 F-4", nation="Germany", battle_rating=4.0)
    client.post("/battles/", json=_log(p51.id, kills=3, deaths=1))
    client.post("/battles/", json=_log(bf109.id, kills=9, deaths=9))

    body = client.get(f"/planes/{p51.id}/stats").json()
    assert body["kills"] == 3
    assert body["battles"] == 1


def test_stats_for_missing_plane_returns_404(client):
    assert client.get("/planes/9999/stats").status_code == 404


def test_deleting_a_plane_removes_its_battle_logs(client, make_plane):
    plane = make_plane()
    client.post("/battles/", json=_log(plane.id))

    client.delete(f"/planes/{plane.id}")
    assert client.get("/battles/").json() == []
