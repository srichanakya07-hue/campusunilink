# UniLink – Chanakya University Student Networking Application

UniLink is a desktop social networking platform built for Chanakya University students using Python, **CustomTkinter**, **SQLite**, and custom in-memory **Data Structures and Algorithms (DSA)**.

---

## 1. Project Architecture & File Overview

The project strictly separates **Persistence**, **Core DSA Engine**, and **User Interface**:

| File / Folder | Role | Key Responsibilities |
| :--- | :--- | :--- |
| `dsa_structures.py` | **Core Data Structures** | From-scratch implementations of `Stack`, `Queue`, `DoublyLinkedList`, `HashTable`, `Trie`, `MinHeap`, and `MaxHeap`. |
| `graph.py` | **Network Graph Engine** | `StudentGraph` using adjacency lists (`dict[str, set]`), BFS, DFS, shortest path, degree of connection, mutual friends, Jaccard similarity, and DFS community detection. |
| `core_engine.py` | **In-Memory DSA Engine** | `UniLinkEngine` orchestrating all in-memory graph, heap-merged feed, Trie prefix search, notification/request queues, navigation/undo stacks, and activity history. |
| `database.py` | **SQLite Persistence** | Stores users (salted PBKDF2-SHA256 password hashes), connections, posts, likes, threaded comments, and notifications. No graph/feed algorithms run in SQL. |
| `main.py` | **CustomTkinter GUI** | Full desktop application: Auth, Forgot Password, Dashboard, Profile & View Profile, Live Trie Search, Requests (In/Out), Connections, Feed, Network Graph Visualizer, Notifications. |
| `console_app.py` | **CLI Front-End** | Lightweight console interface calling the exact same `UniLinkEngine` to demonstrate clean engine/UI separation. |
| `tests/test_unilink.py` | **Automated Test Suite** | 14 `unittest` cases covering all DSA structures, edge cases, persistence, and end-to-end flows. |
| `test_database_graph.py` | **DB Graph Smoke Test** | Verifies loading `unilink.db` into `StudentGraph` and running BFS. |
| `unilink.db` | **SQLite Database** | Persistent application database (original user data preserved). |
| `requirements.txt` | **Dependencies** | `customtkinter`, `pillow` (standard library: `sqlite3`, `hashlib`, `secrets`, `hmac`, `tkinter`, `unittest`). |

---

## 2. Installation & Execution

### Prerequisites
- Python 3.10 or higher (with `tkinter` enabled, included in standard Windows/macOS Python installers).

### Setup & Run
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the Desktop GUI
python main.py

# 3. (Optional) Run the CLI Front-End
python console_app.py

# 4. Run Automated Tests
python tests/test_unilink.py
```

---

## 3. Data Structures & Algorithms Used

| Data Structure / Algorithm | Where Used in UniLink | Why Selected | Time Complexity | Space Complexity |
| :--- | :--- | :--- | :--- | :--- |
| **Graph (Adjacency List)** | `graph.py` (`StudentGraph`) | Sparse social networks have $E \ll V^2$; adjacency sets give $O(1)$ edge checks and $O(V + E)$ traversals. | Add edge: $O(1)$; Neighbours: $O(d \log d)$ | $O(V + E)$ |
| **Breadth-First Search (BFS)** | Shortest connection chain, degree of connection (1st/2nd/3rd), network visualizer | Guarantees shortest unweighted path in $G(V, E)$. | $O(V + E)$ | $O(V)$ |
| **Depth-First Search (DFS)** | Campus community detection (connected components) & graph visualizer | Explores full connected clusters cleanly. | $O(V + E)$ | $O(V)$ |
| **Jaccard Similarity + MaxHeap** | "People You May Know" ranking | Normalizes mutual connections by union size: $\frac{|N(u) \cap N(v)|}{|N(u) \cup N(v)|}$. | $O(V \cdot d + V \log V)$ | $O(V)$ |
| **MaxHeap (k-way Merge)** | Home feed merging connections' time-ordered posts & Trending posts | Merges $K$ sorted user post lists without sorting all posts from scratch. | $O(N \log K)$ | $O(K)$ |
| **Trie (Prefix Tree)** | As-you-type user search by name or username | Matches prefixes in $O(P + K)$ independent of total user count $N$. | Insert: $O(L)$; Search: $O(P + K)$ | $O(\sum L)$ |
| **Hash Table (Separate Chaining)** | `users_table`, `posts_table`, `likes_by_post` | $O(1)$ average-case profile and post lookup by key. | $O(1)$ avg ($O(N)$ worst) | $O(N)$ |
| **Queue (FIFO Linked List)** | BFS traversal, Incoming Requests Queue, Notifications Queue | $O(1)$ `enqueue` and `dequeue` (avoids $O(N)$ `list.pop(0)`). | $O(1)$ per op | $O(N)$ |
| **Stack (LIFO)** | Back Navigation History & Undo Last Connection Removal | Natural LIFO order for screen history and action reversal. | $O(1)$ push/pop | $O(N)$ |
| **Doubly Linked List** | Session Activity History & Recent Searches (bounded) | $O(1)$ prepend at head and $O(1)$ eviction at tail when capacity is reached. | $O(1)$ prepend/evict | $O(C)$ |

---

## 4. Viva Preparation & Demonstration Sequence

### Suggested Demo Sequence (5 Minutes)
1. **Login / Registration**: Register or log in (show PBKDF2-SHA256 hashed passwords in SQLite).
2. **Dashboard**: Point out live stats, quick actions, and "People You May Know" (Jaccard + MaxHeap).
3. **Live Trie Search**: Open **Search**, type a 2-letter prefix (e.g., `sr` or `ga`), show instant Trie suggestions, degree badges (`1st degree`, `2nd degree`), and **Shortest Path**.
4. **Requests & Undo**: Send a request, view **Outgoing Requests** (Cancel), accept an **Incoming Request** (FIFO Queue), remove a connection, and click **↩ Undo Last Removal** (Stack).
5. **Home Feed (Heap Merge)**: Switch between `My Network` (k-way MaxHeap merge) and `Trending` (engagement MaxHeap), edit a post, like, and reply to a comment.
6. **Network Graph Visualizer**: Open **My Network Graph**, run **BFS**, **DFS**, and **Highlight Shortest Path** between two students.
7. **Automated Tests**: Run `python tests/test_unilink.py` to show all 14 unit and integration tests passing.

### Account and comment deletion
- Users can delete only their own comments and replies from the feed. Deleting a top-level comment also removes its replies.
- The profile page includes **Delete Account**. The current password, a warning confirmation, and typing the exact username are required.
- Account deletion runs as a SQLite transaction and removes the account's profile, posts and post interactions, authored comments/replies, likes, connections, and notifications. Other users' accounts and unrelated posts are preserved.
- Local post media is removed only when it is inside the project folder and no remaining post references it.


## 4. Web version (new)

A browser-based UniLink interface is included in `web_app.py`. It reuses the existing SQLite persistence and DSA engine.

### Run locally
```bash
python -m pip install -r requirements.txt
python web_app.py
```
Open `http://127.0.0.1:5000` in your browser. Create a student account or sign in.

The web interface includes registration/login, a campus feed, publishing posts, likes and comments, student search, connection requests, connections, profile editing, notifications, and graph-derived communities.

**Important:** This is a local development version, not a production deployment. Before hosting publicly, configure a strong `UNILINK_SECRET`, add CSRF protection, secure cookies/HTTPS, rate limiting, and review the bundled SQLite database and media for personal data. Do not upload real student data to a public host without permission.
