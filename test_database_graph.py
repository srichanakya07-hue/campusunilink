
from graph import build_graph_from_database

graph = build_graph_from_database()

print("REAL UNILINK GRAPH")
print("------------------")

print("\nAdjacency List:")

for student, friends in graph.adjacency_list.items():
    print(student, "->", sorted(friends))

print("\nTotal Students:", len(graph.adjacency_list))

print("\nBFS from first student:")

if graph.adjacency_list:
    first_student = next(iter(graph.adjacency_list))
    print(graph.bfs(first_student))
else:
    print("No registered students found.")
