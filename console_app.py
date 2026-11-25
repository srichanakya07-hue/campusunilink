"""
console_app.py
--------------
Lightweight CLI front-end for UniLink calling the exact same
`UniLinkEngine` (`core_engine.py`) and `database.py` used by `main.py`.
Demonstrates clean separation between the DSA Core Engine and UI layers.
"""

import getpass
import database
from core_engine import UniLinkEngine


def main():
    engine = UniLinkEngine()
    current_user = None

    print("=== UniLink CLI (Chanakya University Student Network) ===")

    while True:
        if not current_user:
            print("\n1. Login\n2. Register\n3. Exit")
            choice = input("Choose: ").strip()
            if choice == "1":
                u = input("Username: ").strip()
                p = getpass.getpass("Password: ")
                if database.login_user(u, p):
                    current_user = u
                    engine.sync_from_database()
                    print(f"Welcome, @{u}!")
                else:
                    print("Invalid credentials.")
            elif choice == "2":
                u = input("Username: ").strip()
                p = getpass.getpass("Password (min 6 chars): ")
                name = input("Full Name: ").strip()
                prog = input("Programme: ").strip()
                year = input("Year: ").strip()
                skills = input("Skills: ").strip()
                bio = input("Bio: ").strip()
                if len(p) < 6:
                    print("Password too short.")
                elif database.register_user(u, p, name, prog, year, bio, skills):
                    engine.sync_from_database()
                    print("Account created!")
                else:
                    print("Registration failed (username may already exist).")
            elif choice == "3":
                break
        else:
            print(
                f"\n--- @{current_user} ---\n"
                "1. Home Feed (Heap Merge)  2. Create Post  3. Search Users (Trie)\n"
                "4. Requests (Queue)        5. Connections & Path (BFS)  6. People You May Know\n"
                "7. Communities (DFS)       8. Notifications  9. Logout"
            )
            choice = input("Choose: ").strip()

            if choice == "1":
                feed = engine.get_home_feed(current_user)
                if not feed:
                    print("Feed is empty.")
                for post in feed:
                    print(f"[{post['post_id']}] {post['name']} (@{post['username']}) at {post['created_at']}:")
                    print(f"   {post['content']}  (Likes: {post['like_count']}, Comments: {post['comment_count']})")
            elif choice == "2":
                txt = input("Post content: ").strip()
                if database.create_post(current_user, txt):
                    engine.sync_from_database()
                    print("Post published!")
            elif choice == "3":
                prefix = input("Prefix: ").strip()
                for u in engine.search_users_prefix(prefix, exclude_username=current_user):
                    _, label, _ = engine.get_connection_degree_and_path(current_user, u["username"])
                    print(f" - {u['name']} (@{u['username']}) | {u['programme']} | {label}")
            elif choice == "4":
                q = engine.get_incoming_requests_queue(current_user)
                while not q.is_empty():
                    req = q.dequeue()
                    ans = input(f"Request from {req['name']} (@{req['sender']}). Accept/Reject/Skip (a/r/s)? ").strip().lower()
                    if ans == "a":
                        engine.respond_connection_request(req["sender"], current_user, "accepted")
                    elif ans == "r":
                        engine.respond_connection_request(req["sender"], current_user, "rejected")
            elif choice == "5":
                print("Connections:", engine.graph.get_connections(current_user))
                target = input("Check shortest path to username (or Enter to skip): ").strip()
                if target:
                    _, label, path = engine.get_connection_degree_and_path(current_user, target)
                    print(f"Degree: {label}, Path: {path}")
            elif choice == "6":
                for s in engine.get_people_you_may_know(current_user):
                    print(f" - @{s['username']} | mutuals={s['mutual_count']} | jaccard={s['jaccard_score']}")
            elif choice == "7":
                for i, group in enumerate(engine.get_communities(), 1):
                    print(f"Community {i}: {[m['username'] for m in group]}")
            elif choice == "8":
                nq = engine.get_notifications_queue(current_user)
                while not nq.is_empty():
                    n = nq.dequeue()
                    print(f"[{'Read' if n['is_read'] else 'NEW'}] {n['message']}")
                database.mark_notifications_read(current_user)
            elif choice == "9":
                current_user = None


if __name__ == "__main__":
    main()
