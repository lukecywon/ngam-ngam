def auth(token):
    return {"Authorization": f"Bearer {token}"}


def setup_group(client, names=("Aina", "Ben", "Chong")):
    """Create a group as names[0]; the rest join. Returns (group_id, {name: (id, token)})."""
    r = client.post("/groups", json={"name": "Mamak night", "member_name": names[0]})
    assert r.status_code == 201
    body = r.json()
    code = body["group"]["invite_code"]
    people = {names[0]: (body["member"]["id"], body["token"])}
    for name in names[1:]:
        r = client.post("/groups/join", json={"invite_code": code.lower(), "member_name": name})
        assert r.status_code == 200, r.text
        people[name] = (r.json()["member"]["id"], r.json()["token"])
    return body["group"]["id"], people


def nets(client, group_id, token):
    r = client.get(f"/groups/{group_id}/balances", headers=auth(token))
    assert r.status_code == 200
    return {b["name"]: b["net"] for b in r.json()["balances"]}, r.json()["transfers"]


def test_create_and_join(client):
    gid, people = setup_group(client)
    r = client.get(f"/groups/{gid}", headers=auth(people["Ben"][1]))
    assert r.status_code == 200
    assert [m["name"] for m in r.json()["members"]] == ["Aina", "Ben", "Chong"]
    assert len(r.json()["invite_code"]) == 6
    r = client.get("/me", headers=auth(people["Chong"][1]))
    assert r.json() == {"id": people["Chong"][0], "name": "Chong"}


def test_bad_invite_and_auth(client):
    assert client.post("/groups/join", json={"invite_code": "NOPE00", "member_name": "X"}).status_code == 404
    assert client.get("/me").status_code in (401, 403)
    assert client.get("/me", headers=auth("bogus")).status_code == 401


def test_other_group_is_hidden(client):
    gid, _ = setup_group(client)
    _, other = setup_group(client, names=("Dan",))
    tok = other["Dan"][1]
    assert client.get(f"/groups/{gid}", headers=auth(tok)).status_code == 404
    assert client.get(f"/groups/{gid}/bills", headers=auth(tok)).status_code == 404


def test_full_flow(client):
    gid, p = setup_group(client)
    aina, ben, chong = p["Aina"], p["Ben"], p["Chong"]

    # RM 100.00 paid by Aina, split three ways in order Ben, Aina, Chong.
    r = client.post(
        f"/groups/{gid}/bills",
        headers=auth(aina[1]),
        json={
            "description": "Dinner",
            "amount": 10000,
            "payer_id": aina[0],
            "participant_ids": [ben[0], aina[0], chong[0]],
        },
    )
    assert r.status_code == 201, r.text
    shares = r.json()["shares"]
    assert shares == [
        {"member_id": ben[0], "amount": 3334},
        {"member_id": aina[0], "amount": 3333},
        {"member_id": chong[0], "amount": 3333},
    ]
    assert len(client.get(f"/groups/{gid}/bills", headers=auth(ben[1])).json()) == 1

    n, transfers = nets(client, gid, ben[1])
    assert n == {"Aina": 6667, "Ben": -3334, "Chong": -3333}
    assert sum(n.values()) == 0
    assert {(t["from_member_id"], t["to_member_id"], t["amount"]) for t in transfers} == {
        (ben[0], aina[0], 3334),
        (chong[0], aina[0], 3333),
    }

    # Ben pays Aina back.
    r = client.post(
        f"/groups/{gid}/settlements",
        headers=auth(ben[1]),
        json={"to_member_id": aina[0], "amount": 3334},
    )
    assert r.status_code == 201
    sid = r.json()["id"]
    assert r.json()["status"] == "pending"

    # Cannot skip to confirmed; only the payer marks paid.
    assert client.post(f"/settlements/{sid}/confirm", headers=auth(aina[1])).status_code == 409
    assert client.post(f"/settlements/{sid}/paid", headers=auth(aina[1])).status_code == 403

    r = client.post(f"/settlements/{sid}/paid", headers=auth(ben[1]))
    assert r.status_code == 200 and r.json()["status"] == "paid"
    assert r.json()["paid_at"] is not None
    # Paid but unconfirmed does not change balances.
    assert nets(client, gid, ben[1])[0]["Ben"] == -3334
    # Cannot mark paid twice; only recipient confirms.
    assert client.post(f"/settlements/{sid}/paid", headers=auth(ben[1])).status_code == 409
    assert client.post(f"/settlements/{sid}/confirm", headers=auth(ben[1])).status_code == 403

    r = client.post(f"/settlements/{sid}/confirm", headers=auth(aina[1]))
    assert r.status_code == 200 and r.json()["status"] == "confirmed"
    # No going back.
    assert client.post(f"/settlements/{sid}/confirm", headers=auth(aina[1])).status_code == 409

    n, transfers = nets(client, gid, chong[1])
    assert n == {"Aina": 3333, "Ben": 0, "Chong": -3333}
    assert sum(n.values()) == 0
    assert transfers == [{"from_member_id": chong[0], "to_member_id": aina[0], "amount": 3333}]

    listed = client.get(f"/groups/{gid}/settlements", headers=auth(chong[1])).json()
    assert [s["status"] for s in listed] == ["confirmed"]


def test_bill_validation(client):
    gid, p = setup_group(client)
    _, other = setup_group(client, names=("Dan",))
    aina = p["Aina"]
    base = {"description": "x", "amount": 100, "payer_id": aina[0], "participant_ids": [aina[0]]}
    post = lambda **kw: client.post(f"/groups/{gid}/bills", headers=auth(aina[1]), json=base | kw)
    assert post(amount=0).status_code == 422
    assert post(amount=12.5).status_code == 422
    assert post(participant_ids=[]).status_code == 422
    assert post(participant_ids=[aina[0], aina[0]]).status_code == 422
    assert post(participant_ids=[other["Dan"][0]]).status_code == 422
    assert post(payer_id=other["Dan"][0]).status_code == 422


def test_settlement_validation(client):
    gid, p = setup_group(client)
    _, other = setup_group(client, names=("Dan",))
    aina = p["Aina"]
    url = f"/groups/{gid}/settlements"
    assert client.post(url, headers=auth(aina[1]), json={"to_member_id": aina[0], "amount": 5}).status_code == 422
    assert client.post(url, headers=auth(aina[1]), json={"to_member_id": other["Dan"][0], "amount": 5}).status_code == 422
    assert client.post(url, headers=auth(aina[1]), json={"to_member_id": p["Ben"][0], "amount": 0}).status_code == 422
