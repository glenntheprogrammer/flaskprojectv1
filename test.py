import re
import unittest
from unittest.mock import MagicMock, patch

import bcrypt

from app import create_app
from app import models


class LoginTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
        self.client = self.app.test_client()

    def test_login_page_renders(self):
        response = self.client.get("/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="email"', response.data)
        self.assertIn(b'name="password"', response.data)
        self.assertIn(b'action="/login"', response.data)
        self.assertIn(b'name="csrf_token"', response.data)

    @patch("app.models.authenticate_user")
    def test_valid_login_sets_session_and_redirects(self, authenticate_user):
        authenticate_user.return_value = {
            "id": 7,
            "email": "person@example.com",
            "role": "Admin",
        }

        response = self.client.post(
            "/login",
            data={"email": "PERSON@example.com", "password": "valid-password"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/dashboard")
        with self.client.session_transaction() as user_session:
            self.assertEqual(user_session["user_id"], 7)
            self.assertEqual(user_session["email"], "person@example.com")
            self.assertEqual(user_session["role"], "Admin")
            self.assertFalse(user_session.permanent)
        authenticate_user.assert_called_once_with("person@example.com", "valid-password")

    @patch(
        "app.models.authenticate_user",
        return_value={"id": 8, "email": "person@example.com", "role": "User"},
    )
    def test_remember_me_creates_permanent_session(self, authenticate_user):
        response = self.client.post(
            "/login",
            data={
                "email": "person@example.com",
                "password": "valid-password",
                "remember": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as user_session:
            self.assertTrue(user_session.permanent)

    @patch("app.models.authenticate_user", return_value=None)
    def test_invalid_login_does_not_create_session(self, authenticate_user):
        response = self.client.post(
            "/login",
            data={"email": "person@example.com", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn(b"The email or password is incorrect.", response.data)
        with self.client.session_transaction() as user_session:
            self.assertNotIn("user_id", user_session)

    def test_protected_pages_redirect_to_login(self):
        for path in ("/", "/dashboard", "/log", "/users"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.location, "/login")

    @patch("app.models.list_users")
    def test_users_page_displays_database_records_in_datatable(self, list_users):
        list_users.return_value = [
            {
                "id": 12,
                "name": "Example User",
                "email": "example@example.com",
                "phone": "555-0100",
                "role": "User",
                "status": "Active",
                "created_at": None,
                "deleted_at": None,
            },
            {
                "id": 8,
                "name": "Another User",
                "email": "another@example.com",
                "phone": "",
                "role": "User",
                "status": "Active",
                "created_at": None,
                "deleted_at": None,
            },
        ]
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 12
            user_session["role"] = "Admin"

        response = self.client.get("/users")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="usersTable"', response.data)
        self.assertIn(b"Example User", response.data)
        self.assertIn(b"example@example.com", response.data)
        self.assertIn(b".DataTable(", response.data)
        self.assertIn(b'images/flask-logo.svg', response.data)
        row_numbers = re.findall(
            r"<tr>\s*<td>(\d+)</td>\s*<td>([^<]*)</td>",
            response.data.decode(),
        )
        self.assertEqual(row_numbers, [("1", "Example User"), ("2", "Another User")])

        logo_response = self.client.get("/static/images/flask-logo.svg")
        self.assertEqual(logo_response.status_code, 200)
        self.assertIn(b"<svg", logo_response.data)
        logo_response.close()

    @patch("app.models.create_user")
    @patch("app.models.list_users", return_value=[])
    def test_admin_can_create_user(self, list_users, create_user):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 1
            user_session["role"] = "Admin"

        response = self.client.post(
            "/users/create",
            data={
                "name": "New User",
                "email": "new@example.com",
                "phone": "",
                "role": "User",
                "status": "Active",
                "password": "valid-password",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/users")
        create_user.assert_called_once()
        self.assertEqual(create_user.call_args.args[0]["email"], "new@example.com")

    @patch("app.models.create_user")
    @patch("app.models.list_users", return_value=[])
    def test_create_success_is_rendered_as_toast(self, list_users, create_user):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 1
            user_session["role"] = "Admin"

        response = self.client.post(
            "/users/create",
            data={
                "name": "New User",
                "email": "new@example.com",
                "phone": "",
                "role": "User",
                "status": "Active",
                "password": "valid-password",
            },
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'toastr.success("User created successfully.")', response.data)
        self.assertNotIn(b'class="alert alert-success', response.data)
        create_user.assert_called_once()

    @patch("app.models.create_user")
    @patch("app.models.list_users", return_value=[])
    def test_create_user_validation_reopens_modal(self, list_users, create_user):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 1
            user_session["role"] = "Admin"

        response = self.client.post(
            "/users/create",
            data={
                "name": "",
                "email": "bad-email",
                "phone": "",
                "role": "User",
                "status": "Active",
                "password": "short",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b'id="userModal"', response.data)
        self.assertIn(b"Name is required.", response.data)
        self.assertIn(b".modal('show')", response.data)
        create_user.assert_not_called()

    @patch("app.models.list_users", return_value=[])
    def test_regular_user_cannot_access_user_management(self, list_users):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 2
            user_session["role"] = "User"

        response = self.client.get("/users")

        self.assertEqual(response.status_code, 403)

    @patch("app.models.soft_delete_user", return_value=True)
    def test_admin_delete_soft_deletes_user(self, soft_delete_user):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 1
            user_session["role"] = "Admin"

        response = self.client.post("/users/12/delete")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/users")
        soft_delete_user.assert_called_once_with(12)

    def test_logout_clears_session(self):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 7
            user_session["email"] = "person@example.com"

        response = self.client.post("/logout")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/login")
        with self.client.session_transaction() as user_session:
            self.assertNotIn("user_id", user_session)

    @patch("app.models.get_db_connection")
    def test_authentication_accepts_php_bcrypt_hash(self, get_connection):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = {
            "id": 7,
            "email": "person@example.com",
            "password": bcrypt.hashpw(b"valid-password", bcrypt.gensalt()).replace(
                b"$2b$", b"$2y$", 1
            ).decode("ascii"),
            "role": "User",
            "name": "Test User",
        }
        get_connection.return_value = connection

        user = models.authenticate_user("person@example.com", "valid-password")

        self.assertEqual(user["id"], 7)
        query = cursor.execute.call_args.args[0]
        self.assertIn("deleted_at IS NULL", query)
        self.assertIn("LOWER(status) = 'active'", query)
        connection.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
