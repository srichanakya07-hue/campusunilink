"""
database.py
-----------
SQLite persistence layer for UniLink.
Stores users, connections, posts, likes, comments, and notifications.
All algorithmic computations (graph traversal, feed merging, prefix search,
recommendations) are intentionally kept in `graph.py` and `core_engine.py`
in memory, strictly separating persistence from DSA logic.
"""

import sqlite3
import os
import hashlib
import secrets
import hmac

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "unilink.db")


def set_db_path(path):
    """Override the SQLite database path (useful for automated testing)."""
    global DB_PATH
    DB_PATH = path


def connect_db():
    return sqlite3.connect(DB_PATH)


def create_table():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            name TEXT NOT NULL,
            programme TEXT,
            year TEXT,
            bio TEXT,
            skills TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS connections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender TEXT NOT NULL,
            receiver TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            UNIQUE(sender, receiver)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            post_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Safely add media and updated_at columns to existing posts
    cursor.execute("PRAGMA table_info(posts)")
    post_columns = [column[1] for column in cursor.fetchall()]

    if "media_type" not in post_columns:
        cursor.execute("ALTER TABLE posts ADD COLUMN media_type TEXT")

    if "media_path" not in post_columns:
        cursor.execute("ALTER TABLE posts ADD COLUMN media_path TEXT")

    if "updated_at" not in post_columns:
        cursor.execute("ALTER TABLE posts ADD COLUMN updated_at TIMESTAMP")

    # Permanent storage for likes
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS likes (
            like_id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            UNIQUE(post_id, username)
        )
    """)

    # Permanent storage for comments (with optional parent_comment_id for replies)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS comments (
            comment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            comment TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("PRAGMA table_info(comments)")
    comment_columns = [column[1] for column in cursor.fetchall()]
    if "parent_comment_id" not in comment_columns:
        cursor.execute("ALTER TABLE comments ADD COLUMN parent_comment_id INTEGER")

    # Notifications storage
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            notif_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            actor_username TEXT NOT NULL,
            notif_type TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Security question for password recovery
    cursor.execute("PRAGMA table_info(users)")
    user_columns = [column[1] for column in cursor.fetchall()]

    if "security_question" not in user_columns:
        cursor.execute(
            "ALTER TABLE users ADD COLUMN security_question TEXT"
        )

    if "security_answer_hash" not in user_columns:
        cursor.execute(
            "ALTER TABLE users ADD COLUMN security_answer_hash TEXT"
        )

    # Helpful indexes for persistence lookups
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_conn_sender ON connections(sender)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_conn_receiver ON connections(receiver)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_posts_user ON posts(username)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(username, is_read)")

    conn.commit()
    conn.close()


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        100000
    ).hex()


def register_user(username, password, name,
                  programme, year, bio, skills):
    username = (username or "").strip()
    name = (name or "").strip()
    if not username or not password or not name:
        return False

    conn = connect_db()
    cursor = conn.cursor()

    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    try:
        cursor.execute("""
            INSERT INTO users
            (username, password_hash, salt, name,
             programme, year, bio, skills)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            username, password_hash, salt, name,
            programme, year, bio, skills
        ))

        conn.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        conn.close()


def login_user(username, password):
    conn = connect_db()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT password_hash, salt
            FROM users
            WHERE username = ?
        """, (username.strip(),))

        result = cursor.fetchone()

        if result is None:
            return False

        saved_hash, salt = result
        entered_hash = hash_password(password, salt)

        return hmac.compare_digest(
            saved_hash,
            entered_hash
        )

    finally:
        conn.close()


def get_student(username):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT username, name, programme, year, bio, skills
        FROM users WHERE username = ?
    """, (username,))

    student = cursor.fetchone()
    conn.close()

    return student


def get_all_users():
    """Return all users as tuples (username, name, programme, year, bio, skills)."""
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT username, name, programme, year, bio, skills
        FROM users
        ORDER BY name ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows


def search_students(search_text):
    conn = connect_db()
    cursor = conn.cursor()

    search_text = "%" + search_text + "%"

    cursor.execute("""
        SELECT username, name, programme, year, bio, skills
        FROM users
        WHERE name LIKE ? OR username LIKE ?
    """, (search_text, search_text))

    students = cursor.fetchall()
    conn.close()

    return students


def send_request(sender, receiver):
    if sender == receiver:
        return False

    conn = connect_db()
    cursor = conn.cursor()

    # Ensure both users exist
    cursor.execute("SELECT 1 FROM users WHERE username = ?", (receiver,))
    if not cursor.fetchone():
        conn.close()
        return False

    cursor.execute("""
        SELECT id, sender, receiver, status FROM connections
        WHERE (sender = ? AND receiver = ?)
        OR (sender = ? AND receiver = ?)
    """, (sender, receiver, receiver, sender))

    existing = cursor.fetchone()

    if existing:
        conn_id, _, _, status = existing
        if status in ("pending", "accepted"):
            conn.close()
            return False
        # Re-open a previously rejected request with current sender
        cursor.execute("""
            UPDATE connections
            SET sender = ?, receiver = ?, status = 'pending'
            WHERE id = ?
        """, (sender, receiver, conn_id))
        conn.commit()
        conn.close()
        return True

    cursor.execute("""
        INSERT INTO connections (sender, receiver, status)
        VALUES (?, ?, 'pending')
    """, (sender, receiver))

    conn.commit()
    conn.close()
    return True


def cancel_request(sender, receiver):
    """Cancel an outgoing pending connection request."""
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        DELETE FROM connections
        WHERE sender = ? AND receiver = ? AND status = 'pending'
    """, (sender, receiver))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted > 0


def get_requests(username):
    """Return incoming pending requests as (sender, name, programme, year)."""
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT connections.sender, users.name,
               users.programme, users.year
        FROM connections
        JOIN users ON connections.sender = users.username
        WHERE connections.receiver = ?
        AND connections.status = 'pending'
        ORDER BY connections.id ASC
    """, (username,))

    requests = cursor.fetchall()
    conn.close()

    return requests


def get_outgoing_requests(username):
    """Return outgoing pending requests as (receiver, name, programme, year)."""
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT connections.receiver, users.name,
               users.programme, users.year
        FROM connections
        JOIN users ON connections.receiver = users.username
        WHERE connections.sender = ?
        AND connections.status = 'pending'
        ORDER BY connections.id ASC
    """, (username,))

    requests = cursor.fetchall()
    conn.close()
    return requests


def get_connection_status(user1, user2):
    """Return 'self', 'accepted', 'pending_sent', 'pending_received', or 'none'."""
    if user1 == user2:
        return "self"

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT sender, receiver, status FROM connections
        WHERE (sender = ? AND receiver = ?)
           OR (sender = ? AND receiver = ?)
    """, (user1, user2, user2, user1))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return "none"
    sender, _, status = row
    if status == "accepted":
        return "accepted"
    if status == "pending":
        return "pending_sent" if sender == user1 else "pending_received"
    return "none"


def respond_request(sender, receiver, response):
    if response not in ("accepted", "rejected"):
        return False

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE connections
        SET status = ?
        WHERE sender = ? AND receiver = ?
        AND status = 'pending'
    """, (response, sender, receiver))

    changed = cursor.rowcount

    conn.commit()
    conn.close()

    return changed > 0


def restore_connection(user1, user2):
    """Restore an accepted connection (used by Undo stack)."""
    if user1 == user2:
        return False

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id FROM connections
        WHERE (sender = ? AND receiver = ?)
           OR (sender = ? AND receiver = ?)
    """, (user1, user2, user2, user1))
    row = cursor.fetchone()

    if row:
        cursor.execute("UPDATE connections SET status = 'accepted' WHERE id = ?", (row[0],))
    else:
        cursor.execute("""
            INSERT INTO connections (sender, receiver, status)
            VALUES (?, ?, 'accepted')
        """, (user1, user2))

    conn.commit()
    conn.close()
    return True


def get_connections(username):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT users.username, users.name,
               users.programme, users.year
        FROM connections
        JOIN users ON
            (users.username = connections.sender
             OR users.username = connections.receiver)
        WHERE (connections.sender = ?
               OR connections.receiver = ?)
        AND connections.status = 'accepted'
        AND users.username != ?
    """, (username, username, username))

    results = cursor.fetchall()
    conn.close()

    return results


def get_all_accepted_connections():
    """Return all accepted (sender, receiver) pairs for in-memory graph construction."""
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT sender, receiver FROM connections WHERE status = 'accepted'")
    rows = cursor.fetchall()
    conn.close()
    return rows


def create_post(username, content, media_type=None, media_path=None):
    content = (content or "").strip()

    if not content and not media_path:
        return False

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO posts
        (username, content, media_type, media_path)
        VALUES (?, ?, ?, ?)
    """, (username, content, media_type, media_path))

    conn.commit()
    conn.close()

    return True


def edit_post(post_id, username, new_content):
    """Update the text content of a post owned by `username`."""
    new_content = (new_content or "").strip()
    if not new_content:
        return False

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE posts
        SET content = ?, updated_at = CURRENT_TIMESTAMP
        WHERE post_id = ? AND username = ?
    """, (new_content, post_id, username))
    updated = cursor.rowcount
    conn.commit()
    conn.close()
    return updated > 0


def get_posts():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT posts.post_id,
               posts.username,
               users.name,
               posts.content,
               posts.created_at
        FROM posts
        JOIN users ON posts.username = users.username
        ORDER BY posts.post_id DESC
    """)

    posts = cursor.fetchall()
    conn.close()

    return posts


def get_posts_with_media():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT posts.post_id,
               posts.username,
               users.name,
               posts.content,
               posts.created_at,
               posts.media_type,
               posts.media_path
        FROM posts
        JOIN users ON posts.username = users.username
        ORDER BY posts.post_id DESC
    """)

    posts = cursor.fetchall()
    conn.close()

    return posts


def delete_post(post_id, username):
    conn = connect_db()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            DELETE FROM posts
            WHERE post_id = ? AND username = ?
        """, (post_id, username))

        deleted = cursor.rowcount

        if deleted > 0:
            cursor.execute(
                "DELETE FROM likes WHERE post_id = ?",
                (post_id,)
            )
            cursor.execute(
                "DELETE FROM comments WHERE post_id = ?",
                (post_id,)
            )

        conn.commit()
        return deleted > 0

    except Exception as error:
        conn.rollback()
        print("Error deleting post:", error)
        return False

    finally:
        conn.close()


# ==========================================
# LIKE FUNCTIONS
# ==========================================

def toggle_like(post_id, username):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT like_id FROM likes
        WHERE post_id = ? AND username = ?
    """, (post_id, username))

    existing = cursor.fetchone()

    if existing:
        cursor.execute("""
            DELETE FROM likes
            WHERE post_id = ? AND username = ?
        """, (post_id, username))
        liked = False
    else:
        cursor.execute("""
            INSERT INTO likes (post_id, username)
            VALUES (?, ?)
        """, (post_id, username))
        liked = True

    conn.commit()
    conn.close()

    return liked


def get_like_count(post_id):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*) FROM likes
        WHERE post_id = ?
    """, (post_id,))

    count = cursor.fetchone()[0]
    conn.close()

    return count


def has_liked(post_id, username):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT 1 FROM likes
        WHERE post_id = ? AND username = ?
    """, (post_id, username))

    liked = cursor.fetchone() is not None
    conn.close()

    return liked


def get_all_likes():
    """Return all (post_id, username) pairs."""
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT post_id, username FROM likes")
    rows = cursor.fetchall()
    conn.close()
    return rows


# ==========================================
# COMMENT FUNCTIONS
# ==========================================

def add_comment(post_id, username, comment, parent_comment_id=None):
    comment = (comment or "").strip()

    if not comment:
        return False

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO comments (post_id, username, comment, parent_comment_id)
        VALUES (?, ?, ?, ?)
    """, (post_id, username, comment, parent_comment_id))

    conn.commit()
    conn.close()

    return True


def get_comments(post_id):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT comments.comment_id,
               comments.username,
               users.name,
               comments.comment,
               comments.created_at
        FROM comments
        JOIN users ON comments.username = users.username
        WHERE comments.post_id = ?
        ORDER BY comments.comment_id ASC
    """, (post_id,))

    comments = cursor.fetchall()
    conn.close()

    return comments


def get_comments_threaded(post_id):
    """Return comments including parent_comment_id for threaded replies."""
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT comments.comment_id,
               comments.username,
               users.name,
               comments.comment,
               comments.created_at,
               comments.parent_comment_id
        FROM comments
        JOIN users ON comments.username = users.username
        WHERE comments.post_id = ?
        ORDER BY comments.comment_id ASC
    """, (post_id,))
    comments = cursor.fetchall()
    conn.close()
    return comments


def get_all_comments():
    """Return all (comment_id, post_id, username) tuples."""
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT comment_id, post_id, username FROM comments")
    rows = cursor.fetchall()
    conn.close()
    return rows


def delete_comment(comment_id, username):
    """Delete a comment/reply only when it belongs to username.

    Deleting a top-level comment also removes its direct replies so the thread
    cannot be left with orphaned replies. Deleting a reply removes only that reply.
    """
    conn = connect_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT parent_comment_id FROM comments WHERE comment_id = ? AND username = ?",
            (comment_id, username),
        )
        row = cursor.fetchone()
        if row is None:
            return False

        parent_comment_id = row[0]
        if parent_comment_id is None:
            cursor.execute("DELETE FROM comments WHERE parent_comment_id = ?", (comment_id,))
        cursor.execute(
            "DELETE FROM comments WHERE comment_id = ? AND username = ?",
            (comment_id, username),
        )
        deleted = cursor.rowcount > 0
        conn.commit()
        return deleted
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_account(username):
    """Permanently delete one account and all data owned by or tied to it.

    The operation is transactional. Other users' accounts and unrelated posts
    are preserved. Returns True only when the account row was deleted.
    """
    if not username:
        return False

    conn = connect_db()
    cursor = conn.cursor()
    media_paths = []
    try:
        cursor.execute("SELECT post_id, media_path FROM posts WHERE username = ?", (username,))
        owned_posts = cursor.fetchall()
        post_ids = [row[0] for row in owned_posts]
        media_paths = [row[1] for row in owned_posts if row[1]]

        # Find comments authored by this user and every reply nested beneath them.
        cursor.execute("SELECT comment_id FROM comments WHERE username = ?", (username,))
        comment_ids = {row[0] for row in cursor.fetchall()}
        frontier = set(comment_ids)
        while frontier:
            placeholders = ",".join("?" for _ in frontier)
            cursor.execute(
                f"SELECT comment_id FROM comments WHERE parent_comment_id IN ({placeholders})",
                tuple(frontier),
            )
            children = {row[0] for row in cursor.fetchall()} - comment_ids
            comment_ids.update(children)
            frontier = children

        # Comments on posts owned by the account must also disappear.
        if post_ids:
            placeholders = ",".join("?" for _ in post_ids)
            cursor.execute(
                f"SELECT comment_id FROM comments WHERE post_id IN ({placeholders})",
                tuple(post_ids),
            )
            comment_ids.update(row[0] for row in cursor.fetchall())

        if comment_ids:
            placeholders = ",".join("?" for _ in comment_ids)
            cursor.execute(
                f"DELETE FROM comments WHERE comment_id IN ({placeholders})",
                tuple(comment_ids),
            )

        if post_ids:
            placeholders = ",".join("?" for _ in post_ids)
            cursor.execute(f"DELETE FROM likes WHERE post_id IN ({placeholders})", tuple(post_ids))

        cursor.execute("DELETE FROM likes WHERE username = ?", (username,))
        cursor.execute("DELETE FROM posts WHERE username = ?", (username,))
        cursor.execute(
            "DELETE FROM connections WHERE sender = ? OR receiver = ?",
            (username, username),
        )
        cursor.execute(
            "DELETE FROM notifications WHERE username = ? OR actor_username = ?",
            (username, username),
        )
        cursor.execute("DELETE FROM users WHERE username = ?", (username,))
        deleted = cursor.rowcount > 0
        conn.commit()

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    # Remove local media only when it is inside this project folder and no
    # remaining post references it. File cleanup must not undo the DB commit.
    if deleted and media_paths:
        base_dir = os.path.realpath(os.path.dirname(os.path.abspath(__file__)))
        check_conn = connect_db()
        try:
            for media_path in media_paths:
                if not media_path:
                    continue
                candidate = os.path.realpath(media_path)
                try:
                    inside_project = os.path.commonpath([base_dir, candidate]) == base_dir
                except ValueError:
                    inside_project = False
                if not inside_project or not os.path.isfile(candidate):
                    continue
                check_cursor = check_conn.cursor()
                check_cursor.execute("SELECT 1 FROM posts WHERE media_path = ? LIMIT 1", (media_path,))
                if check_cursor.fetchone() is None:
                    try:
                        os.remove(candidate)
                    except OSError:
                        pass
        finally:
            check_conn.close()

    return deleted


# ==========================================
# NOTIFICATIONS FUNCTIONS
# ==========================================

def add_notification(username, actor_username, notif_type, message):
    """Persist a notification for `username` (unless actor == username)."""
    if not username or username == actor_username:
        return False

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO notifications (username, actor_username, notif_type, message)
        VALUES (?, ?, ?, ?)
    """, (username, actor_username, notif_type, message))
    conn.commit()
    conn.close()
    return True


def get_notifications(username, unread_only=False):
    """Return notifications ordered oldest-first (FIFO) or newest."""
    conn = connect_db()
    cursor = conn.cursor()
    query = """
        SELECT notif_id, actor_username, notif_type, message, is_read, created_at
        FROM notifications
        WHERE username = ?
    """
    if unread_only:
        query += " AND is_read = 0"
    query += " ORDER BY notif_id ASC"
    cursor.execute(query, (username,))
    rows = cursor.fetchall()
    conn.close()
    return rows


def mark_notifications_read(username):
    """Mark all notifications for `username` as read."""
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE notifications
        SET is_read = 1
        WHERE username = ? AND is_read = 0
    """, (username,))
    conn.commit()
    conn.close()
    return True


# ==========================================
# UPDATE STUDENT PROFILE
# ==========================================

def update_student(username, name, programme, year, bio, skills):
    conn = connect_db()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            UPDATE users
            SET name = ?,
                programme = ?,
                year = ?,
                bio = ?,
                skills = ?
            WHERE username = ?
        """, (
            name,
            programme,
            year,
            bio,
            skills,
            username
        ))

        conn.commit()

        return cursor.rowcount > 0

    finally:
        conn.close()


# ==========================================
# REMOVE CONNECTION
# ==========================================

def remove_connection(username, other_username):
    conn = connect_db()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            DELETE FROM connections
            WHERE status = 'accepted'
            AND (
                (sender = ? AND receiver = ?)
                OR
                (sender = ? AND receiver = ?)
            )
        """, (
            username,
            other_username,
            other_username,
            username
        ))

        deleted = cursor.rowcount
        conn.commit()
        return deleted > 0

    finally:
        conn.close()


# ==========================================
# FORGOT PASSWORD FUNCTIONS
# ==========================================

def save_security_question(username, question, answer):
    conn = connect_db()
    cursor = conn.cursor()

    answer_hash = hashlib.sha256(
        answer.strip().lower().encode()
    ).hexdigest()

    cursor.execute("""
        UPDATE users
        SET security_question = ?,
            security_answer_hash = ?
        WHERE username = ?
    """, (question, answer_hash, username))

    updated = cursor.rowcount

    conn.commit()
    conn.close()

    return updated > 0


def get_security_question(username):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT security_question
        FROM users
        WHERE username = ?
    """, (username,))

    result = cursor.fetchone()
    conn.close()

    return result[0] if result else None


def verify_security_answer(username, answer):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT security_answer_hash
        FROM users
        WHERE username = ?
    """, (username,))

    result = cursor.fetchone()
    conn.close()

    if not result or not result[0]:
        return False

    entered_hash = hashlib.sha256(
        answer.strip().lower().encode()
    ).hexdigest()

    return hmac.compare_digest(result[0], entered_hash)


def reset_password(username, new_password):
    conn = connect_db()
    cursor = conn.cursor()

    salt = secrets.token_hex(16)
    password_hash = hash_password(new_password, salt)

    cursor.execute("""
        UPDATE users
        SET password_hash = ?,
            salt = ?
        WHERE username = ?
    """, (password_hash, salt, username))

    updated = cursor.rowcount

    conn.commit()
    conn.close()

    return updated > 0


# Create tables automatically on import
create_table()
