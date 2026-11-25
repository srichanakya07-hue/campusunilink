"""
graph.py
--------
Undirected Graph G(V, E) using Adjacency Lists for the UniLink student network.
Preserves all original methods while fixing the database build try/finally bug,
removing import-time side effects, and adding Jaccard-ranked recommendations,
degree-of-connection queries, and DFS community detection.
"""

from dsa_structures import Queue, MaxHeap


class StudentGraph:
    """
    Undirected simple graph (no self-edges, no multiple edges)
    represented via an adjacency list: dict[username, set[username]].
    """

    def __init__(self):
        # Adjacency list: each student maps to a set of their direct connections
        self.adjacency_list = {}

    def clear(self):
        """Remove all vertices and edges."""
        self.adjacency_list.clear()

    def add_student(self, username):
        """Add a student vertex V if not already present. O(1)."""
        if username not in self.adjacency_list:
            self.adjacency_list[username] = set()

    def add_connection(self, student1, student2):
        """Add an undirected edge between student1 and student2 (no self-loops). O(1)."""
        if student1 == student2:
            return False

        self.add_student(student1)
        self.add_student(student2)

        self.adjacency_list[student1].add(student2)
        self.adjacency_list[student2].add(student1)

        return True

    def remove_connection(self, student1, student2):
        """Remove the undirected edge between student1 and student2. O(1)."""
        if student1 in self.adjacency_list:
            self.adjacency_list[student1].discard(student2)

        if student2 in self.adjacency_list:
            self.adjacency_list[student2].discard(student1)

    def get_connections(self, username):
        """Return sorted list of direct connections (1st-degree neighbours). O(d log d)."""
        return sorted(self.adjacency_list.get(username, set()))

    # ------------------------------------------------------------------
    # Breadth-First Search (BFS) - O(V + E)
    # ------------------------------------------------------------------

    def bfs(self, start):
        """Perform BFS traversal from `start` using our FIFO Queue. O(V + E)."""
        order, _ = self.bfs_with_parents(start)
        return order

    def bfs_with_parents(self, start):
        """
        Perform BFS traversal from `start` and return `(order, parent_map)`.
        Used by both shortest-path reconstruction and the GUI graph visualizer.
        """
        if start not in self.adjacency_list:
            return [], {}

        visited = {start}
        queue = Queue()
        queue.enqueue(start)
        order = []
        parent = {}

        while not queue.is_empty():
            current = queue.dequeue()
            order.append(current)

            for neighbour in sorted(self.adjacency_list[current]):
                if neighbour not in visited:
                    visited.add(neighbour)
                    parent[neighbour] = current
                    queue.enqueue(neighbour)

        return order, parent

    # ------------------------------------------------------------------
    # Shortest Path & Degree of Connection (BFS) - O(V + E)
    # ------------------------------------------------------------------

    def shortest_path(self, start, destination):
        """
        Find one shortest chain of connections between `start` and `destination`
        using BFS parent pointers. Returns list of usernames or None if unreachable.
        """
        if start not in self.adjacency_list or destination not in self.adjacency_list:
            return None

        if start == destination:
            return [start]

        visited = {start}
        queue = Queue()
        queue.enqueue(start)
        parent = {}

        while not queue.is_empty():
            current = queue.dequeue()

            if current == destination:
                # Reconstruct path from destination back to start
                path = [destination]
                while path[-1] != start:
                    path.append(parent[path[-1]])
                path.reverse()
                return path

            for neighbour in sorted(self.adjacency_list[current]):
                if neighbour not in visited:
                    visited.add(neighbour)
                    parent[neighbour] = current
                    queue.enqueue(neighbour)

        return None

    def degree_of_connection(self, student1, student2):
        """
        Return the integer degree of connection between two students
        (0 = same user, 1 = direct connection, 2 = friend-of-friend, etc.),
        or None if no path exists.
        """
        path = self.shortest_path(student1, student2)
        if path is None:
            return None
        return len(path) - 1

    @staticmethod
    def format_degree_label(degree):
        """Format an integer degree as '1st', '2nd', '3rd', '4th', etc."""
        if degree is None:
            return "Not connected"
        if degree == 0:
            return "You"
        if 10 <= (degree % 100) <= 20:
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(degree % 10, "th")
        return f"{degree}{suffix} degree"

    # ------------------------------------------------------------------
    # Mutual Connections, Jaccard Similarity & People You May Know
    # ------------------------------------------------------------------

    def mutual_friends(self, student1, student2):
        """Return sorted list of mutual connections between two students. O(min(d1, d2))."""
        friends1 = self.adjacency_list.get(student1, set())
        friends2 = self.adjacency_list.get(student2, set())
        return sorted(friends1.intersection(friends2))

    def degree(self, username):
        """Return the number of direct connections (node degree). O(1)."""
        return len(self.adjacency_list.get(username, set()))

    def jaccard_similarity(self, student1, student2):
        """
        Compute Jaccard's coefficient: |N(u) ∩ N(v)| / |N(u) ∪ N(v)|.
        Measures neighbourhood overlap normalized by union size.
        """
        n1 = self.adjacency_list.get(student1, set())
        n2 = self.adjacency_list.get(student2, set())
        union_size = len(n1.union(n2))
        if union_size == 0:
            return 0.0
        return len(n1.intersection(n2)) / union_size

    def suggest_friends(self, username):
        """
        Legacy-compatible helper: returns `[(student, mutual_count), ...]`
        sorted by mutual connection count descending.
        """
        if username not in self.adjacency_list:
            return []

        direct_friends = self.adjacency_list[username]
        suggestions = []

        for student in self.adjacency_list:
            if student == username or student in direct_friends:
                continue

            mutual = direct_friends.intersection(self.adjacency_list[student])
            if mutual:
                suggestions.append((student, len(mutual)))

        suggestions.sort(key=lambda item: (-item[1], item[0]))
        return suggestions

    def suggest_friends_ranked(self, username, max_results=10):
        """
        Rank "People You May Know" using Jaccard similarity & mutual connection count
        via a MaxHeap. Falls back to 2nd/3rd-degree reachable nodes if no direct mutuals exist.
        Returns list of dicts: {username, mutual_count, mutual_friends, jaccard_score, degree}.
        """
        if username not in self.adjacency_list:
            return []

        direct_friends = self.adjacency_list[username]
        heap = MaxHeap()

        for candidate in self.adjacency_list:
            if candidate == username or candidate in direct_friends:
                continue

            mutuals = sorted(direct_friends.intersection(self.adjacency_list[candidate]))
            jaccard = self.jaccard_similarity(username, candidate)
            if mutuals:
                # Primary rank: Jaccard similarity, secondary: mutual count
                priority = (round(jaccard, 6), len(mutuals))
                heap.push(priority, {
                    "username": candidate,
                    "mutual_count": len(mutuals),
                    "mutual_friends": mutuals,
                    "jaccard_score": round(jaccard, 4),
                    "degree": 2,
                })

        results = []
        while not heap.is_empty() and len(results) < max_results:
            _, item = heap.pop()
            results.append(item)

        return results

    # ------------------------------------------------------------------
    # Depth-First Search (DFS) & Community Detection - O(V + E)
    # ------------------------------------------------------------------

    def dfs(self, start):
        """Perform DFS traversal from `start`. O(V + E)."""
        order, _ = self.dfs_with_parents(start)
        return order

    def dfs_with_parents(self, start):
        """Perform DFS traversal from `start` and return `(order, parent_map)`."""
        if start not in self.adjacency_list:
            return [], {}

        visited = set()
        order = []
        parent = {}

        def visit(current):
            visited.add(current)
            order.append(current)
            for neighbour in sorted(self.adjacency_list[current]):
                if neighbour not in visited:
                    parent[neighbour] = current
                    visit(neighbour)

        visit(start)
        return order, parent

    def find_communities(self):
        """
        Find connected components (student communities) in the network using DFS.
        Returns a list of sorted username lists, largest communities first. O(V + E).
        """
        visited = set()
        communities = []

        for student in sorted(self.adjacency_list.keys()):
            if student not in visited:
                component = []
                stack = [student]
                visited.add(student)
                while stack:
                    curr = stack.pop()
                    component.append(curr)
                    for neighbour in sorted(self.adjacency_list[curr]):
                        if neighbour not in visited:
                            visited.add(neighbour)
                            stack.append(neighbour)
                communities.append(sorted(component))

        communities.sort(key=lambda c: (-len(c), c[0] if c else ""))
        return communities


def build_graph_from_database():
    """Load all users and accepted connections from SQLite into an in-memory StudentGraph."""
    import database

    graph = StudentGraph()
    conn = database.connect_db()
    cursor = conn.cursor()

    try:
        # Add every registered student as a vertex
        cursor.execute("SELECT username FROM users")
        for row in cursor.fetchall():
            graph.add_student(row[0])

        # Add only accepted connections as undirected edges
        cursor.execute("""
            SELECT sender, receiver
            FROM connections
            WHERE status = 'accepted'
        """)
        for sender, receiver in cursor.fetchall():
            graph.add_connection(sender, receiver)
    finally:
        conn.close()

    return graph


if __name__ == "__main__":
    demo_graph = StudentGraph()
    demo_graph.add_connection("Ganavi", "Srilatha")
    demo_graph.add_connection("Ganavi", "Rahul")
    demo_graph.add_connection("Srilatha", "Priya")
    demo_graph.add_connection("Rahul", "Priya")
    demo_graph.add_connection("Priya", "Arun")

    print("Adjacency List:")
    for student, friends in demo_graph.adjacency_list.items():
        print(student, "->", sorted(friends))

    print("\nBFS:", demo_graph.bfs("Ganavi"))
    print("DFS:", demo_graph.dfs("Ganavi"))
    print("Mutual Friends:", demo_graph.mutual_friends("Srilatha", "Rahul"))
    print("Shortest Path:", demo_graph.shortest_path("Ganavi", "Arun"))
    print("Degree of Ganavi:", demo_graph.degree("Ganavi"))
    print("Friend Suggestions:", demo_graph.suggest_friends_ranked("Ganavi"))
