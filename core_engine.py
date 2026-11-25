"""
core_engine.py
--------------
In-memory Core Engine for UniLink.
Separates all Data Structures & Algorithms from both SQLite persistence
(`database.py`) and user interfaces (`main.py` GUI / `console_app.py` CLI).

Data Structures Used:
- HashTable (Separate Chaining): O(1) user & post lookup in memory
- Trie (Prefix Tree): As-you-type user search by name or username
- StudentGraph (Adjacency List): BFS shortest path, degree of connection,
  mutual connections, Jaccard-ranked People You May Know, DFS communities
- MaxHeap: k-way merge of connections' posts for Home Feed + Trending ranking
- Queue (FIFO): Incoming connection requests & notifications processing
- Stack (LIFO): Back navigation history & Undo stack (connection removal)
- DoublyLinkedList: Bounded Activity History & Recent Searches
"""

import database
from graph import StudentGraph
from dsa_structures import (
    Stack,
    Queue,
    DoublyLinkedList,
    HashTable,
    Trie,
    MaxHeap,
)


class UniLinkEngine:
    """Central in-memory DSA engine for UniLink."""

    def __init__(self):
        self.users_table = HashTable(initial_capacity=64)
        self.posts_table = HashTable(initial_capacity=64)
        self.posts_by_user = HashTable(initial_capacity=64)
        self.likes_by_post = HashTable(initial_capacity=64)
        self.comments_by_post = HashTable(initial_capacity=64)

        self.search_trie = Trie()
        self.graph = StudentGraph()

        self.nav_stack = Stack(max_size=30)
        self.undo_stack = Stack(max_size=20)
        self.activity_history = DoublyLinkedList(max_size=50)
        self.recent_searches = DoublyLinkedList(max_size=8)

        self.sync_from_database()

    # ------------------------------------------------------------------
    # Synchronization (Persistence -> In-Memory Structures)
    # ------------------------------------------------------------------

    def sync_from_database(self):
        """
        Load all persisted records from SQLite into in-memory DSA structures.
        All subsequent queries, traversals, feed merges, and searches run in Python memory.
        """
        database.create_table()

        self.users_table.clear()
        self.posts_table.clear()
        self.posts_by_user.clear()
        self.likes_by_post.clear()
        self.comments_by_post.clear()
        self.search_trie.clear()
        self.graph.clear()

        # 1. Load users into HashTable, Trie, and Graph vertices
        for row in database.get_all_users():
            username, name, programme, year, bio, skills = row
            user_dict = {
                "username": username,
                "name": name,
                "programme": programme or "",
                "year": year or "",
                "bio": bio or "",
                "skills": skills or "",
            }
            self.users_table.put(username, user_dict)
            self.graph.add_student(username)
            self.posts_by_user.put(username, [])

            # Index username, full name, and individual name tokens in Trie
            self.search_trie.insert(username, username)
            self.search_trie.insert(name, username)
            for token in (name or "").split():
                self.search_trie.insert(token, username)

        # 2. Load accepted connections into Adjacency List Graph
        for sender, receiver in database.get_all_accepted_connections():
            if self.users_table.contains(sender) and self.users_table.contains(receiver):
                self.graph.add_connection(sender, receiver)

        # 3. Load likes and comments counts in memory
        for post_id, liker in database.get_all_likes():
            likers = self.likes_by_post.get(post_id)
            if likers is None:
                likers = set()
                self.likes_by_post.put(post_id, likers)
            likers.add(liker)

        for comment_id, post_id, commenter in database.get_all_comments():
            c_list = self.comments_by_post.get(post_id)
            if c_list is None:
                c_list = []
                self.comments_by_post.put(post_id, c_list)
            c_list.append((comment_id, commenter))

        # 4. Load posts (already newest-first from DB, so each user's list is time-ordered)
        for row in database.get_posts_with_media():
            post_id, username, name, content, created_at, media_type, media_path = row
            post_dict = {
                "post_id": post_id,
                "username": username,
                "name": name,
                "content": content or "",
                "created_at": str(created_at),
                "media_type": media_type,
                "media_path": media_path,
                "like_count": len(self.likes_by_post.get(post_id, set())),
                "comment_count": len(self.comments_by_post.get(post_id, [])),
            }
            self.posts_table.put(post_id, post_dict)
            user_posts = self.posts_by_user.get(username)
            if user_posts is None:
                user_posts = []
                self.posts_by_user.put(username, user_posts)
            user_posts.append(post_dict)

    # ------------------------------------------------------------------
    # Navigation Stack & Activity History
    # ------------------------------------------------------------------

    def record_navigation(self, page_name, *args):
        """Push a visited screen onto the navigation Stack."""
        top = self.nav_stack.peek()
        entry = (page_name, args)
        if top != entry:
            self.nav_stack.push(entry)

    def go_back(self):
        """Pop current screen and return previous `(page_name, args)` or None."""
        if self.nav_stack.size() <= 1:
            return None
        self.nav_stack.pop()  # discard current screen
        return self.nav_stack.peek()

    def clear_navigation(self):
        self.nav_stack.clear()

    def log_activity(self, description):
        """Prepend an activity entry to the DoublyLinkedList."""
        self.activity_history.prepend(description)

    def get_activity_history(self):
        return self.activity_history.to_list()

    def record_search(self, keyword):
        """Track recent search queries in a bounded DoublyLinkedList."""
        kw = (keyword or "").strip()
        if not kw:
            return
        self.recent_searches.remove_value(kw)
        self.recent_searches.prepend(kw)

    def get_recent_searches(self):
        return self.recent_searches.to_list()

    # ------------------------------------------------------------------
    # User Lookup & Trie Prefix Search
    # ------------------------------------------------------------------

    def get_user(self, username):
        """O(1) average lookup in the in-memory HashTable."""
        return self.users_table.get(username)

    def search_users_prefix(self, prefix, exclude_username=None, limit=20):
        """
        As-you-type prefix search using the in-memory Trie + HashTable.
        Falls back to substring scan in memory if prefix yields no Trie hits
        and query is at least 2 characters.
        """
        query = (prefix or "").strip().lower()
        if not query:
            return []

        matched_usernames = self.search_trie.search_prefix(query, limit=limit + 5)
        results = []
        seen = set()

        for uname in matched_usernames:
            if uname == exclude_username or uname in seen:
                continue
            user = self.users_table.get(uname)
            if user:
                seen.add(uname)
                results.append(user)
                if len(results) >= limit:
                    return results



        return results

    def search_posts(self, keyword, current_user=None, scope="all"):
        """Search posts in memory by keyword across content, author name, or username."""
        query = (keyword or "").strip().lower()
        if not query:
            return []

        allowed_users = None
        if scope == "connections" and current_user:
            allowed_users = set(self.graph.get_connections(current_user))
            allowed_users.add(current_user)

        heap = MaxHeap()
        for post in self.posts_table.values():
            if allowed_users is not None and post["username"] not in allowed_users:
                continue
            text = f"{post['content']} {post['name']} {post['username']}".lower()
            if query in text:
                heap.push((post["created_at"], post["post_id"]), post)

        results = []
        while not heap.is_empty():
            _, post = heap.pop()
            results.append(post)
        return results

    # ------------------------------------------------------------------
    # Graph & Networking Operations (In-Memory)
    # ------------------------------------------------------------------

    def get_connection_degree_and_path(self, user1, user2):
        """Return `(degree_int, formatted_label, path_list)` using BFS."""
        path = self.graph.shortest_path(user1, user2)
        if path is None:
            return None, "Not connected", None
        degree = len(path) - 1
        return degree, self.graph.format_degree_label(degree), path

    def get_mutual_connections(self, user1, user2):
        """Return list of user dicts for mutual connections."""
        mutual_usernames = self.graph.mutual_friends(user1, user2)
        return [self.users_table.get(u) for u in mutual_usernames if self.users_table.get(u)]

    def get_people_you_may_know(self, username, limit=8):
        """
        Return ranked "People You May Know" using Jaccard similarity + MaxHeap.
        Excludes users with an already pending request.
        """
        ranked = self.graph.suggest_friends_ranked(username, max_results=limit * 2)
        results = []
        for item in ranked:
            candidate = item["username"]
            status = database.get_connection_status(username, candidate)
            if status in ("accepted", "pending_sent", "pending_received"):
                continue
            user = self.users_table.get(candidate)
            if user:
                enriched = dict(item)
                enriched["user"] = user
                results.append(enriched)
                if len(results) >= limit:
                    break
        return results

    def get_communities(self):
        """Return student communities (connected components) using DFS."""
        raw_groups = self.graph.find_communities()
        communities = []
        for group in raw_groups:
            members = [self.users_table.get(u) for u in group if self.users_table.get(u)]
            if members:
                communities.append(members)
        return communities

    # ------------------------------------------------------------------
    # Connections & Undo Stack
    # ------------------------------------------------------------------

    def send_connection_request(self, sender, receiver):
        if database.send_request(sender, receiver):
            sender_user = self.get_user(sender)
            sender_name = sender_user["name"] if sender_user else sender
            database.add_notification(
                receiver, sender, "request",
                f"{sender_name} (@{sender}) sent you a connection request."
            )
            self.log_activity(f"Sent connection request to @{receiver}")
            return True
        return False

    def cancel_connection_request(self, sender, receiver):
        if database.cancel_request(sender, receiver):
            self.log_activity(f"Cancelled connection request to @{receiver}")
            return True
        return False

    def respond_connection_request(self, sender, receiver, response):
        if database.respond_request(sender, receiver, response):
            if response == "accepted":
                self.graph.add_connection(sender, receiver)
                receiver_user = self.get_user(receiver)
                receiver_name = receiver_user["name"] if receiver_user else receiver
                database.add_notification(
                    sender, receiver, "accepted",
                    f"{receiver_name} (@{receiver}) accepted your connection request."
                )
                self.log_activity(f"Accepted connection request from @{sender}")
            else:
                self.log_activity(f"Rejected connection request from @{sender}")
            return True
        return False

    def remove_connection_with_undo(self, username, other_username):
        """Remove a connection and push onto the Undo Stack."""
        if database.remove_connection(username, other_username):
            self.graph.remove_connection(username, other_username)
            self.undo_stack.push(("remove_connection", username, other_username))
            self.log_activity(f"Removed connection @{other_username}")
            return True
        return False

    def undo_last_action(self):
        """Pop and reverse the most recent undoable action on the Undo Stack."""
        if self.undo_stack.is_empty():
            return False, "Nothing to undo."

        action = self.undo_stack.pop()
        kind = action[0]

        if kind == "remove_connection":
            _, u1, u2 = action
            if database.restore_connection(u1, u2):
                self.graph.add_connection(u1, u2)
                self.log_activity(f"Undid removal of connection @{u2}")
                return True, f"Restored connection with @{u2}."

        return False, "Could not undo action."

    # ------------------------------------------------------------------
    # Queues: Incoming Requests & Notifications
    # ------------------------------------------------------------------

    def get_incoming_requests_queue(self, username):
        """Return a FIFO Queue of incoming connection requests."""
        q = Queue()
        for req in database.get_requests(username):
            q.enqueue({
                "sender": req[0],
                "name": req[1],
                "programme": req[2] or "",
                "year": req[3] or "",
            })
        return q

    def get_notifications_queue(self, username, unread_only=False):
        """Return a FIFO Queue of notifications."""
        q = Queue()
        for row in database.get_notifications(username, unread_only=unread_only):
            q.enqueue({
                "notif_id": row[0],
                "actor": row[1],
                "type": row[2],
                "message": row[3],
                "is_read": bool(row[4]),
                "created_at": str(row[5]),
            })
        return q

    # ------------------------------------------------------------------
    # Heap-Merged Home Feed & Trending Posts
    # ------------------------------------------------------------------

    def get_home_feed(self, username, filter_mode="connections", sort_mode="newest"):
        """
        Build the user's feed in memory.
        - `filter_mode="connections"` (default): merges posts from direct connections
          plus the user's own posts via a k-way MaxHeap merge over each user's
          time-ordered post list!
        - `filter_mode="mine"`: only the user's own posts.
        - `filter_mode="all"`: all campus posts.
        - `sort_mode="newest"`: newest first by (created_at, post_id).
        - `sort_mode="trending"`: highest engagement (likes + 2*comments) first via MaxHeap.
        """
        if filter_mode == "mine":
            target_users = [username]
        elif filter_mode == "connections":
            target_users = self.graph.get_connections(username) + [username]
        else:
            target_users = self.users_table.keys()

        if sort_mode == "trending":
            heap = MaxHeap()
            for u in target_users:
                for post in (self.posts_by_user.get(u) or []):
                    score = post["like_count"] + 2 * post["comment_count"]
                    heap.push((score, post["created_at"], post["post_id"]), post)
            merged = []
            while not heap.is_empty():
                _, post = heap.pop()
                merged.append(post)
            return merged

        # Explicit k-way merge using MaxHeap over each user's time-ordered post list
        heap = MaxHeap()
        user_lists = {}
        for u in target_users:
            u_posts = self.posts_by_user.get(u) or []
            if u_posts:
                user_lists[u] = u_posts
                first = u_posts[0]
                heap.push((first["created_at"], first["post_id"]), (u, 0, first))

        merged = []
        while not heap.is_empty():
            _, (u, idx, post) = heap.pop()
            merged.append(post)
            next_idx = idx + 1
            if next_idx < len(user_lists[u]):
                nxt = user_lists[u][next_idx]
                heap.push((nxt["created_at"], nxt["post_id"]), (u, next_idx, nxt))

        return merged

    def get_trending_posts(self, username, limit=5):
        """Return top trending posts among connections using a MaxHeap."""
        feed = self.get_home_feed(username, filter_mode="connections", sort_mode="trending")
        return [p for p in feed if (p["like_count"] + p["comment_count"]) > 0][:limit]

    # ------------------------------------------------------------------
    # Likes, Comments & Notifications Integration
    # ------------------------------------------------------------------

    def toggle_like_post(self, post_id, username):
        liked = database.toggle_like(post_id, username)
        post = self.posts_table.get(post_id)
        if liked and post and post["username"] != username:
            actor = self.get_user(username)
            actor_name = actor["name"] if actor else username
            database.add_notification(
                post["username"], username, "like",
                f"{actor_name} (@{username}) liked your post."
            )
        self.sync_from_database()
        return liked

    def add_post_comment(self, post_id, username, comment_text, parent_comment_id=None):
        ok = database.add_comment(post_id, username, comment_text, parent_comment_id=parent_comment_id)
        if ok:
            post = self.posts_table.get(post_id)
            actor = self.get_user(username)
            actor_name = actor["name"] if actor else username
            if post and post["username"] != username:
                database.add_notification(
                    post["username"], username, "comment",
                    f"{actor_name} (@{username}) commented on your post: \"{comment_text[:50]}\""
                )
            self.log_activity(f"Commented on post #{post_id}")
            self.sync_from_database()
        return ok

    # ------------------------------------------------------------------
    # User Statistics
    # ------------------------------------------------------------------

    def get_user_stats(self, username):
        """Compute summary statistics for a student from in-memory structures."""
        my_posts = self.posts_by_user.get(username) or []
        likes_received = sum(p["like_count"] for p in my_posts)
        comments_received = sum(p["comment_count"] for p in my_posts)
        unread_notifs = len(database.get_notifications(username, unread_only=True))
        pending_in = len(database.get_requests(username))
        pending_out = len(database.get_outgoing_requests(username))

        return {
            "connections": self.graph.degree(username),
            "posts": len(my_posts),
            "likes_received": likes_received,
            "comments_received": comments_received,
            "unread_notifications": unread_notifs,
            "pending_incoming": pending_in,
            "pending_outgoing": pending_out,
        }
