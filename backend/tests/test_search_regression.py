"""Regression tests for restaurant search, dataset honesty, spice/keyword parsing,
closed restaurant filtering, vegetarian restrictions, and Docker DATASET_DIR config.
"""

from pathlib import Path
import yaml

from app.auth.security import authenticate_bearer_token
from app.database import SessionLocal
from app.mcp.server import current_user_id_ctx, tool_search_restaurants


def _eval_token(client, diet="nonveg", allergens=None, city="Bengaluru", budget=500) -> str:
    r = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
    )
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _h(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_bengaluru_chicken_biryani_honestly_empty_with_clear_note(client):
    """Dataset has 0 chicken biryani dishes in Bengaluru, but 18 open restaurants exist.
    Search must honestly return 0 and explain that open restaurants DO exist.
    """
    tok = _eval_token(client, diet="nonveg", city="Bengaluru")
    r = client.get(
        "/api/restaurants?city=Bengaluru&query=chicken%20biryani&only_open=true",
        headers=_h(tok),
    )
    assert r.status_code == 200
    assert r.json()["count"] == 0

    # Verify via MCP tool that the returned note honestly reports 18 of 20 open in Bengaluru
    with SessionLocal() as db:
        u = authenticate_bearer_token(db, tok)
        uid = u.id
    ctx_tok = current_user_id_ctx.set(uid)
    try:
        mcp_res = tool_search_restaurants(query="chicken biryani", city="Bengaluru", min_spice=3, only_open=True)
    finally:
        current_user_id_ctx.reset(ctx_tok)

    assert mcp_res.ok is True
    assert mcp_res.count == 0
    assert "18 of 20 restaurants are currently open in Bengaluru" in mcp_res.note
    assert "Do NOT tell the user that no restaurants are open" in mcp_res.note
    assert "Hyderabad" in mcp_res.note and "Chennai" in mcp_res.note and "Mumbai" in mcp_res.note

    # Meanwhile, Hyderabad DOES have open chicken biryani restaurants (R004, R028, R076, R100)
    r_hyd = client.get(
        "/api/restaurants?city=Hyderabad&query=chicken%20biryani&only_open=true",
        headers=_h(tok),
    )
    assert r_hyd.status_code == 200
    hyd_ids = {x["id"] for x in r_hyd.json()["restaurants"]}
    assert hyd_ids == {"R004", "R028", "R076", "R100"}


def test_spicy_chicken_search_in_bengaluru(client):
    """Both query='spicy chicken' and query='chicken' + min_spice=3 must return the 12
    open Bengaluru restaurants that serve spicy (spice_level >= 3) chicken dishes.
    """
    tok = _eval_token(client, diet="nonveg", city="Bengaluru")
    r1 = client.get("/api/restaurants?city=Bengaluru&query=spicy%20chicken&only_open=true", headers=_h(tok))
    r2 = client.get("/api/restaurants?city=Bengaluru&query=chicken&min_spice=3&only_open=true", headers=_h(tok))
    assert r1.status_code == 200 and r2.status_code == 200

    ids_1 = {x["id"] for x in r1.json()["restaurants"]}
    ids_2 = {x["id"] for x in r2.json()["restaurants"]}
    assert len(ids_1) == 12
    assert ids_1 == ids_2
    # Closed Bengaluru restaurants must be excluded
    assert "R013" not in ids_1
    assert "R091" not in ids_1


def test_no_matching_restaurants_and_no_misleading_biryani_dessert_match(client):
    """R031 ('Biryani Express 31', cuisine='Desserts') must NOT match a dish query
    for 'biryani' as having 25 biryani dishes, yet MUST still be findable by its full name or cuisine.
    """
    tok = _eval_token(client, diet="nonveg", city="Bengaluru")

    # Non-existent keyword returns 0
    r_none = client.get("/api/restaurants?city=Bengaluru&query=martian%20tacos&only_open=true", headers=_h(tok))
    assert r_none.status_code == 200 and r_none.json()["count"] == 0

    # Single keyword 'biryani' in Bengaluru must NOT falsely return Desserts shop R031
    r_bir = client.get("/api/restaurants?city=Bengaluru&query=biryani&only_open=true", headers=_h(tok))
    assert r_bir.status_code == 200
    assert r_bir.json()["count"] == 0

    # Explicit restaurant name lookup still finds R031
    r_exact = client.get("/api/restaurants?city=Bengaluru&query=Biryani%20Express%2031&only_open=true", headers=_h(tok))
    assert r_exact.status_code == 200
    assert any(x["id"] == "R031" for x in r_exact.json()["restaurants"])


def test_closed_restaurants_filtering_in_bengaluru(client):
    """R013 and R091 are closed in Bengaluru: excluded when only_open=true,
    included with is_open=false when only_open=false.
    """
    tok = _eval_token(client, diet="nonveg", city="Bengaluru")
    open_res = client.get("/api/restaurants?city=Bengaluru&only_open=true&limit=50", headers=_h(tok)).json()
    all_res = client.get("/api/restaurants?city=Bengaluru&only_open=false&limit=50", headers=_h(tok)).json()

    open_ids = {x["id"] for x in open_res["restaurants"]}
    all_by_id = {x["id"]: x for x in all_res["restaurants"]}

    assert open_res["count"] == 18
    assert all_res["count"] == 20
    assert "R013" not in open_ids and "R091" not in open_ids
    assert all_by_id["R013"]["is_open"] is False
    assert all_by_id["R091"]["is_open"] is False


def test_vegetarian_profile_restrictions_on_chicken_search(client):
    """A vegetarian profile must NEVER receive chicken / non-veg matches."""
    veg_tok = _eval_token(client, diet="veg", city="Bengaluru")
    for q in ("chicken", "spicy%20chicken", "chicken%20biryani"):
        r = client.get(f"/api/restaurants?city=Bengaluru&query={q}&only_open=true", headers=_h(veg_tok))
        assert r.status_code == 200
        assert r.json()["count"] == 0

    # Verify MCP note explains diet filter when veg user asks for chicken
    with SessionLocal() as db:
        u = authenticate_bearer_token(db, veg_tok)
        uid = u.id
    ctx_tok = current_user_id_ctx.set(uid)
    try:
        mcp_res = tool_search_restaurants(query="chicken", city="Bengaluru", only_open=True)
    finally:
        current_user_id_ctx.reset(ctx_tok)
    assert mcp_res.count == 0
    assert "diet='veg'" in mcp_res.note
    assert "18 of 20 restaurants are currently open in Bengaluru" in mcp_res.note


def test_docker_compose_overrides_dataset_dir_for_container():
    """docker-compose.yml must set DATASET_DIR=/app/data/twiggy_genie_v1 under environment:
    so backend/.env's relative '../data/twiggy_genie_v1' does not break Docker seeding.
    """
    compose_path = Path(__file__).resolve().parent.parent.parent / "docker-compose.yml"
    data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    backend_env = data["services"]["backend"]["environment"]
    assert backend_env.get("DATASET_DIR") == "/app/data/twiggy_genie_v1"


def test_pizza_unavailable_in_hyderabad_honestly_empty(client):
    """Dataset has zero pizza dishes globally; Hyderabad search must return 0 honestly."""
    tok = _eval_token(client, diet="nonveg", city="Hyderabad")
    with SessionLocal() as db:
        uid = authenticate_bearer_token(db, tok).id
    ctx_tok = current_user_id_ctx.set(uid)
    try:
        res = tool_search_restaurants(query="pizza", city="Hyderabad", only_open=True)
    finally:
        current_user_id_ctx.reset(ctx_tok)
    assert res.count == 0
    assert "19 of 20 restaurants are currently open in Hyderabad" in res.note
    assert "matching open restaurants do exist in other cities" not in res.note.lower()


def test_sweets_and_mithai_map_to_desserts_without_false_seafood_match(client):
    """sweet/sweets/mithai map to Desserts cuisine, never matching Seafood R040 Sweet Express 40."""
    # Hyderabad: 0 results + cross-city hint Bengaluru (5), Delhi (3), Pune (4)
    hyd_tok = _eval_token(client, diet="veg", city="Hyderabad")
    with SessionLocal() as db:
        hyd_uid = authenticate_bearer_token(db, hyd_tok).id
    ctx_tok = current_user_id_ctx.set(hyd_uid)
    try:
        hyd_res = tool_search_restaurants(query="sweets", city="Hyderabad", only_open=True)
    finally:
        current_user_id_ctx.reset(ctx_tok)
    assert hyd_res.count == 0
    assert "Bengaluru (5)" in hyd_res.note
    assert "Delhi (3)" in hyd_res.note
    assert "Pune (4)" in hyd_res.note
    assert "R040" not in hyd_res.note

    # Bengaluru: 5 open Desserts restaurants
    blr_tok = _eval_token(client, diet="veg", city="Bengaluru")
    blr_res = client.get("/api/restaurants?city=Bengaluru&query=sweets&only_open=true&limit=25", headers=_h(blr_tok)).json()
    assert blr_res["count"] == 5
    assert all(r["cuisine"] == "Desserts" and r["is_open"] is True for r in blr_res["restaurants"])

    # Delhi: 3 open Desserts restaurants; closed R039 Sweet Kitchen 39 excluded
    del_tok = _eval_token(client, diet="veg", city="Delhi")
    del_res = client.get("/api/restaurants?city=Delhi&query=sweets&only_open=true&limit=25", headers=_h(del_tok)).json()
    del_ids = {r["id"] for r in del_res["restaurants"]}
    assert del_res["count"] == 3
    assert "R039" not in del_ids
    assert all(r["cuisine"] == "Desserts" and r["is_open"] is True for r in del_res["restaurants"])

    # Pune: mithai returns 4 open Desserts restaurants
    pune_tok = _eval_token(client, diet="veg", city="Pune")
    pune_res = client.get("/api/restaurants?city=Pune&query=mithai&only_open=true&limit=25", headers=_h(pune_tok)).json()
    assert pune_res["count"] == 4
    assert all(r["cuisine"] == "Desserts" and r["is_open"] is True for r in pune_res["restaurants"])

    # Peanut-allergic profile: Peanut Chikki excluded from safe menu results & blocked from cart
    pn_tok = _eval_token(client, diet="veg", city="Bengaluru")
    client.put("/api/profile", json={"allergens": ["peanut"]}, headers=_h(pn_tok))
    menu = client.get("/api/restaurants/R007/menu", headers=_h(pn_tok)).json()
    chikki_dishes = [d for d in menu["dishes"] if "peanut chikki" in d["name"].lower()]
    assert chikki_dishes, "Expected Peanut Chikki in R007 dataset menu"
    assert all(d["safe_for_user"] is False and d["allergen_ok"] is False for d in chikki_dishes)
    blocked = client.post("/api/cart/items", json={"dish_id": chikki_dishes[0]["id"], "quantity": 1}, headers=_h(pn_tok))
    assert blocked.status_code == 400
    assert blocked.json()["detail"]["code"] == "ALLERGEN_VIOLATION"
