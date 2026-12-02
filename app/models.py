import bcrypt
import pymysql
from flask import current_app


def get_db_connection():
    return pymysql.connect(
        host=current_app.config["DB_HOST"],
        port=current_app.config["DB_PORT"],
        user=current_app.config["DB_USER"],
        password=current_app.config["DB_PASSWORD"],
        database=current_app.config["DB_NAME"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=5,
    )


def list_users():
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, name, email, phone, role, status, created_at, deleted_at
                FROM users
                ORDER BY id DESC
                """
            )
            return cursor.fetchall()
    finally:
        connection.close()


def get_active_user(user_id):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, name, email, phone, role, status
                FROM users
                WHERE id = %s AND deleted_at IS NULL
                """,
                (user_id,),
            )
            return cursor.fetchone()
    finally:
        connection.close()


def _hash_password(password):
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    if password_hash.startswith(b"$2b$"):
        password_hash = b"$2y$" + password_hash[4:]
    return password_hash.decode("ascii")


def create_user(data):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO users (name, email, password, phone, role, status)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    data["name"],
                    data["email"],
                    _hash_password(data["password"]),
                    data["phone"] or None,
                    data["role"],
                    data["status"],
                ),
            )
        connection.commit()
    except pymysql.MySQLError:
        connection.rollback()
        raise
    finally:
        connection.close()


def update_user(user_id, data):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            if data["password"]:
                cursor.execute(
                    """
                    UPDATE users
                    SET name = %s, email = %s, password = %s, phone = %s,
                        role = %s, status = %s
                    WHERE id = %s AND deleted_at IS NULL
                    """,
                    (
                        data["name"],
                        data["email"],
                        _hash_password(data["password"]),
                        data["phone"] or None,
                        data["role"],
                        data["status"],
                        user_id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    UPDATE users
                    SET name = %s, email = %s, phone = %s, role = %s, status = %s
                    WHERE id = %s AND deleted_at IS NULL
                    """,
                    (
                        data["name"],
                        data["email"],
                        data["phone"] or None,
                        data["role"],
                        data["status"],
                        user_id,
                    ),
                )
        connection.commit()
    except pymysql.MySQLError:
        connection.rollback()
        raise
    finally:
        connection.close()


def delete_user(user_id):
    connection = None
    try:
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM users
                WHERE id = %s
                """,
                (user_id,),
            )
            deleted = cursor.rowcount > 0
        connection.commit()
        return deleted
    except pymysql.MySQLError:
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if connection is not None:
            connection.close()


def authenticate_user(email, password):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, email, password, role, name
                FROM users
                WHERE email = %s
                  AND LOWER(status) = 'active'
                  AND deleted_at IS NULL
                LIMIT 1
                """,
                (email,),
            )
            user = cursor.fetchone()
    finally:
        connection.close()

    if user is None:
        return None

    password_bytes = password.encode("utf-8")[:72]
    password_hash = user["password"]
    if isinstance(password_hash, str):
        password_hash = password_hash.encode("ascii")

    try:
        if not bcrypt.checkpw(password_bytes, password_hash):
            return None
    except ValueError:
        current_app.logger.warning("Invalid bcrypt hash for user id %s", user["id"])
        return None

    return user
