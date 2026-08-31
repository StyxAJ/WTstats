"""CRUD, validation and filtering on /planes/."""

from backend.tests.conftest import plane_payload


# --------------------------------------------------------------------------
# CRUD happy paths
# --------------------------------------------------------------------------
def test_create_plane(client):
    response = client.post("/planes/", json=plane_payload())
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "P-51D-5"
    assert body["battle_rating"] == 4.7
    assert body["armament"] == ["6x 12.7mm M2 Browning"]
    assert isinstance(body["id"], int)


def test_list_planes(client, make_plane):
    make_plane(name="P-51D-5")
    make_plane(name="Bf 109 F-4", nation="Germany", battle_rating=4.0)

    response = client.get("/planes/")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_plane(client, make_plane):
    plane = make_plane()
    response = client.get(f"/planes/{plane.id}")
    assert response.status_code == 200
    assert response.json()["name"] == "P-51D-5"


def test_update_plane(client, make_plane):
    plane = make_plane()
    response = client.put(f"/planes/{plane.id}", json={"battle_rating": 5.0})
    assert response.status_code == 200
    assert response.json()["battle_rating"] == 5.0
    # Untouched fields survive a partial update.
    assert response.json()["name"] == "P-51D-5"


def test_delete_plane(client, make_plane):
    plane = make_plane()
    assert client.delete(f"/planes/{plane.id}").status_code == 204
    assert client.get(f"/planes/{plane.id}").status_code == 404


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------
def test_get_missing_plane_returns_404(client):
    assert client.get("/planes/9999").status_code == 404


def test_update_missing_plane_returns_404(client):
    assert client.put("/planes/9999", json={"rank": 5}).status_code == 404


def test_delete_missing_plane_returns_404(client):
    assert client.delete("/planes/9999").status_code == 404


def test_battle_rating_as_string_returns_422(client):
    payload = plane_payload(battle_rating="four point seven")
    assert client.post("/planes/", json=payload).status_code == 422


def test_unknown_nation_returns_422(client):
    assert client.post("/planes/", json=plane_payload(nation="Atlantis")).status_code == 422


def test_unknown_plane_type_returns_422(client):
    assert client.post("/planes/", json=plane_payload(plane_type="dirigible")).status_code == 422


def test_duplicate_name_returns_409(client):
    assert client.post("/planes/", json=plane_payload()).status_code == 201
    assert client.post("/planes/", json=plane_payload()).status_code == 409


# --------------------------------------------------------------------------
# Filtering
# --------------------------------------------------------------------------
def _seed_filter_set(make_plane):
    make_plane(name="P-51D-5", nation="USA", battle_rating=4.7, rank=4, plane_type="fighter")
    make_plane(name="A-26B-50", nation="USA", battle_rating=5.3, rank=4, plane_type="bomber")
    make_plane(name="Bf 109 F-4", nation="Germany", battle_rating=4.0, rank=3, plane_type="fighter")
    make_plane(name="Ta 152 H-1", nation="Germany", battle_rating=6.0, rank=5, plane_type="interceptor")
    make_plane(name="I-15bis", nation="USSR", battle_rating=1.0, rank=1, plane_type="fighter")


def test_filter_by_nation(client, make_plane):
    _seed_filter_set(make_plane)
    body = client.get("/planes/", params={"nation": "USA"}).json()
    assert {p["name"] for p in body} == {"P-51D-5", "A-26B-50"}


def test_filter_by_plane_type(client, make_plane):
    _seed_filter_set(make_plane)
    body = client.get("/planes/", params={"plane_type": "fighter"}).json()
    assert {p["name"] for p in body} == {"P-51D-5", "Bf 109 F-4", "I-15bis"}


def test_filter_by_rank(client, make_plane):
    _seed_filter_set(make_plane)
    body = client.get("/planes/", params={"rank": 4}).json()
    assert {p["name"] for p in body} == {"P-51D-5", "A-26B-50"}


def test_filter_by_br_range(client, make_plane):
    _seed_filter_set(make_plane)
    body = client.get("/planes/", params={"br_min": 4.0, "br_max": 5.3}).json()
    assert {p["name"] for p in body} == {"P-51D-5", "A-26B-50", "Bf 109 F-4"}


def test_br_range_bounds_are_inclusive(client, make_plane):
    _seed_filter_set(make_plane)
    body = client.get("/planes/", params={"br_min": 4.7, "br_max": 4.7}).json()
    assert [p["name"] for p in body] == ["P-51D-5"]


def test_filters_combine(client, make_plane):
    _seed_filter_set(make_plane)
    body = client.get(
        "/planes/",
        params={"nation": "USA", "plane_type": "fighter", "br_min": 4.0, "br_max": 5.0},
    ).json()
    assert [p["name"] for p in body] == ["P-51D-5"]


def test_filter_matching_nothing_returns_empty_list(client, make_plane):
    _seed_filter_set(make_plane)
    response = client.get("/planes/", params={"nation": "Japan"})
    assert response.status_code == 200
    assert response.json() == []
