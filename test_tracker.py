import os

os.environ.update(DATABASE_URL="sqlite://", PRODUCTION="0")
import unittest
from app import app, db, Project, User, generate_password_hash
from domain import initial, compute, validate


class Tracker(unittest.TestCase):
    def setUp(self):
        self.ctx = app.app_context()
        self.ctx.push()
        db.create_all()
        db.session.add(Project(id=1, data=initial()))
        self.c = app.test_client()
        self.pwd = os.urandom(15).hex()
        for name in ["admin", "cliente"]:
            db.session.add(
                User(
                    name=name,
                    password=generate_password_hash(self.pwd),
                    admin=name == "admin",
                )
            )
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def login(self, name):
        token = self.c.get("/api/session").json["csrf"]
        self.h = {
            "X-CSRF": self.c.post(
                "/api/login",
                headers={"X-CSRF": token},
                json=dict(name=name, password=self.pwd),
            ).json["csrf"]
        }

    def test_roles(self):
        self.assertEqual(self.c.get("/api/project").status_code, 401)
        self.login("admin")
        body = dict(
            group="phases",
            revision=1,
            row=dict(initial()["phases"][3], manual=45),
            reason="Revisión",
        )
        self.assertEqual(self.c.post("/api/change", json=body).status_code, 403)
        res = self.c.post("/api/change", headers=self.h, json=body)
        self.assertEqual(res.json["events"][0]["previous"], 30)
        self.assertEqual(
            self.c.post("/api/change", headers=self.h, json=body).status_code, 409
        )
        self.login("cliente")
        self.assertEqual(
            self.c.post("/api/change", headers=self.h, json=body).status_code, 403
        )
        data = self.c.get("/api/project").json
        self.assertFalse(data["events"] or data["users"])
        self.assertEqual(data["project"]["phases"][3]["pct"], 45)

    def test_reports(self):
        self.login("cliente")
        for fmt, magic in [("pdf", b"%PDF"), ("xlsx", b"PK")]:
            r = self.c.get(f"/api/report/{fmt}?start=2026-12-01&end=2026-12-31")
            self.assertTrue(r.data.startswith(magic))

    def test_calculation(self):
        x = compute(initial())
        self.assertEqual(round(x["pct"]), 38)
        self.assertEqual(x["packages"][3]["configured"], 13)
        x["phases"][3]["manual"] = None
        x["tasks"][0]["level"] = "Aprobado"
        self.assertGreater(compute(x)["phases"][3]["pct"], 0)

    def test_cycle(self):
        x = initial()
        x["tasks"][0]["depends"] = x["tasks"][0]["id"]
        with self.assertRaises(ValueError):
            validate(x)
