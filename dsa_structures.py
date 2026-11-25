"""
dsa_structures.py
-----------------
Custom, from-scratch implementations of core Data Structures for UniLink.
No external libraries or database queries are used here; every structure
operates purely in memory so that the core engine's algorithmic behaviour
and time/space complexities are transparent and verifiable.
"""


# ==============================================================================
# 1. STACK (LIFO) - Used for Navigation History & Undo Operations
# ==============================================================================

class Stack:
    """Array-backed Last-In, First-Out (LIFO) Stack."""

    def __init__(self, max_size=None):
        self._items = []
        self._max_size = max_size

    def push(self, item):
        """Push an item onto the top of the stack. O(1) amortized."""
        if self._max_size is not None and len(self._items) >= self._max_size:
            self._items.pop(0)
        self._items.append(item)

    def pop(self):
        """Remove and return the top item. Raises IndexError if empty. O(1)."""
        if self.is_empty():
            raise IndexError("Pop from empty stack")
        return self._items.pop()

    def peek(self):
        """Return the top item without removing it, or None if empty. O(1)."""
        if self.is_empty():
            return None
        return self._items[-1]

    def is_empty(self):
        """Return True if the stack has no elements. O(1)."""
        return len(self._items) == 0

    def size(self):
        """Return the number of items in the stack. O(1)."""
        return len(self._items)

    def clear(self):
        """Remove all items from the stack. O(1)."""
        self._items.clear()

    def to_list(self):
        """Return a shallow copy of stack items from bottom to top. O(n)."""
        return list(self._items)


# ==============================================================================
# 2. QUEUE (FIFO) - Used for BFS, Pending Requests & Notifications
# ==============================================================================

class _QueueNode:
    """Internal singly-linked node for O(1) FIFO Queue operations."""

    def __init__(self, value):
        self.value = value
        self.next = None


class Queue:
    """
    Linked-list backed First-In, First-Out (FIFO) Queue.
    Avoids the O(n) cost of Python list.pop(0) by maintaining head and tail pointers.
    """

    def __init__(self):
        self._head = None
        self._tail = None
        self._size = 0

    def enqueue(self, item):
        """Add an item to the back of the queue. O(1)."""
        node = _QueueNode(item)
        if self._tail is None:
            self._head = node
            self._tail = node
        else:
            self._tail.next = node
            self._tail = node
        self._size += 1

    def dequeue(self):
        """Remove and return the front item. Raises IndexError if empty. O(1)."""
        if self.is_empty():
            raise IndexError("Dequeue from empty queue")
        value = self._head.value
        self._head = self._head.next
        if self._head is None:
            self._tail = None
        self._size -= 1
        return value

    def peek(self):
        """Return the front item without removing it, or None if empty. O(1)."""
        return None if self._head is None else self._head.value

    def is_empty(self):
        """Return True if the queue is empty. O(1)."""
        return self._size == 0

    def size(self):
        """Return the number of items in the queue. O(1)."""
        return self._size

    def clear(self):
        """Remove all items from the queue. O(1)."""
        self._head = None
        self._tail = None
        self._size = 0

    def to_list(self):
        """Return items from front to back as a Python list. O(n)."""
        result = []
        current = self._head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result


# ==============================================================================
# 3. DOUBLY LINKED LIST - Used for Activity History & Recent Searches
# ==============================================================================

class LinkedListNode:
    """Node for DoublyLinkedList."""

    def __init__(self, value):
        self.value = value
        self.prev = None
        self.next = None


class DoublyLinkedList:
    """
    Doubly Linked List with optional capacity bound.
    Supports O(1) prepend/append and O(1) tail eviction when bounded.
    """

    def __init__(self, max_size=None):
        self.head = None
        self.tail = None
        self._size = 0
        self._max_size = max_size

    def prepend(self, value):
        """Insert a new value at the front (most recent). O(1)."""
        node = LinkedListNode(value)
        if self.head is None:
            self.head = node
            self.tail = node
        else:
            node.next = self.head
            self.head.prev = node
            self.head = node
        self._size += 1
        self._enforce_limit_from_tail()
        return node

    def append(self, value):
        """Insert a new value at the back. O(1)."""
        node = LinkedListNode(value)
        if self.tail is None:
            self.head = node
            self.tail = node
        else:
            node.prev = self.tail
            self.tail.next = node
            self.tail = node
        self._size += 1
        self._enforce_limit_from_head()
        return node

    def _enforce_limit_from_tail(self):
        if self._max_size is not None and self._size > self._max_size:
            self.remove_node(self.tail)

    def _enforce_limit_from_head(self):
        if self._max_size is not None and self._size > self._max_size:
            self.remove_node(self.head)

    def remove_node(self, node):
        """Remove a specific node in O(1)."""
        if node is None:
            return
        if node.prev is not None:
            node.prev.next = node.next
        else:
            self.head = node.next

        if node.next is not None:
            node.next.prev = node.prev
        else:
            self.tail = node.prev

        node.prev = None
        node.next = None
        self._size -= 1

    def remove_value(self, value):
        """Remove the first occurrence of value. O(n)."""
        current = self.head
        while current is not None:
            if current.value == value:
                self.remove_node(current)
                return True
            current = current.next
        return False

    def clear(self):
        """Clear all nodes. O(1)."""
        self.head = None
        self.tail = None
        self._size = 0

    def size(self):
        """Return number of elements. O(1)."""
        return self._size

    def to_list(self):
        """Return elements from head to tail. O(n)."""
        items = []
        current = self.head
        while current is not None:
            items.append(current.value)
            current = current.next
        return items


# ==============================================================================
# 4. HASH TABLE (Separate Chaining) - Used for O(1) User & Post Lookup
# ==============================================================================

class HashTable:
    """
    Custom Hash Table using separate chaining and dynamic resizing.
    Provides O(1) average-case insert, lookup, and delete by string/hashable key.
    """

    def __init__(self, initial_capacity=32):
        self._capacity = max(8, initial_capacity)
        self._buckets = [[] for _ in range(self._capacity)]
        self._size = 0

    def _hash(self, key):
        """Polynomial rolling hash for strings (falls back to hash() for others)."""
        if isinstance(key, str):
            h = 0
            for ch in key:
                h = (h * 31 + ord(ch)) % self._capacity
            return h
        return hash(key) % self._capacity

    def _resize(self, new_capacity):
        """Rehash all key-value pairs into a larger bucket array. O(n)."""
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = [[] for _ in range(self._capacity)]
        self._size = 0
        for bucket in old_buckets:
            for k, v in bucket:
                self.put(k, v)

    def put(self, key, value):
        """Insert or update key -> value. O(1) average."""
        if (self._size + 1) / self._capacity > 0.75:
            self._resize(self._capacity * 2)

        idx = self._hash(key)
        bucket = self._buckets[idx]
        for i, (k, _) in enumerate(bucket):
            if k == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))
        self._size += 1

    def get(self, key, default=None):
        """Retrieve value for key, or default if absent. O(1) average."""
        idx = self._hash(key)
        for k, v in self._buckets[idx]:
            if k == key:
                return v
        return default

    def delete(self, key):
        """Remove key if present. Returns True if deleted. O(1) average."""
        idx = self._hash(key)
        bucket = self._buckets[idx]
        for i, (k, _) in enumerate(bucket):
            if k == key:
                bucket.pop(i)
                self._size -= 1
                return True
        return False

    def contains(self, key):
        """Return True if key exists in the table. O(1) average."""
        idx = self._hash(key)
        return any(k == key for k, _ in self._buckets[idx])

    def keys(self):
        """Return all keys. O(n + capacity)."""
        return [k for bucket in self._buckets for k, _ in bucket]

    def values(self):
        """Return all values. O(n + capacity)."""
        return [v for bucket in self._buckets for _, v in bucket]

    def items(self):
        """Return all (key, value) pairs. O(n + capacity)."""
        return [(k, v) for bucket in self._buckets for k, v in bucket]

    def clear(self):
        """Reset the hash table. O(capacity)."""
        self._buckets = [[] for _ in range(self._capacity)]
        self._size = 0

    def __len__(self):
        return self._size

    def __contains__(self, key):
        return self.contains(key)


# ==============================================================================
# 5. TRIE (Prefix Tree) - Used for As-You-Type User Search Suggestions
# ==============================================================================

class TrieNode:
    """Single node in a Prefix Trie."""

    def __init__(self):
        self.children = {}
        self.is_end = False
        self.records = set()


class Trie:
    """
    Case-insensitive Prefix Tree (Trie) for fast autocomplete suggestions.
    Supports indexing both full names (including word tokens) and usernames.
    """

    def __init__(self):
        self.root = TrieNode()

    def insert(self, key, record_id):
        """
        Insert a searchable string `key` mapped to `record_id`.
        Time Complexity: O(L) where L = len(key).
        """
        normalized = (key or "").strip().lower()
        if not normalized:
            return
        node = self.root
        for ch in normalized:
            if ch not in node.children:
                node.children[ch] = TrieNode()
            node = node.children[ch]
        node.is_end = True
        node.records.add(record_id)

    def search_prefix(self, prefix, limit=10):
        """
        Return a list of unique record_ids whose indexed keys start with `prefix`.
        Time Complexity: O(P + K) where P = len(prefix), K = nodes visited in subtree.
        """
        normalized = (prefix or "").strip().lower()
        if not normalized:
            return []

        node = self.root
        for ch in normalized:
            if ch not in node.children:
                return []
            node = node.children[ch]

        results = []
        seen = set()
        self._collect(node, results, seen, limit)
        return results

    def _collect(self, node, results, seen, limit):
        if limit is not None and len(results) >= limit:
            return
        if node.is_end:
            for rec in sorted(node.records):
                if rec not in seen:
                    seen.add(rec)
                    results.append(rec)
                    if limit is not None and len(results) >= limit:
                        return
        for ch in sorted(node.children.keys()):
            self._collect(node.children[ch], results, seen, limit)
            if limit is not None and len(results) >= limit:
                return

    def clear(self):
        """Reset the Trie. O(1)."""
        self.root = TrieNode()


# ==============================================================================
# 6. BINARY HEAPS (MinHeap & MaxHeap) - Used for Feed Merging & Ranking
# ==============================================================================

class MinHeap:
    """
    Binary Min-Heap implemented over a dynamic array.
    Stores comparable items or tuples `(priority, tie_breaker, payload)`.
    """

    def __init__(self):
        self._data = []

    def push(self, item):
        """Insert item and sift up. O(log n)."""
        self._data.append(item)
        self._sift_up(len(self._data) - 1)

    def pop(self):
        """Remove and return smallest item. O(log n)."""
        if self.is_empty():
            raise IndexError("Pop from empty MinHeap")
        top = self._data[0]
        last = self._data.pop()
        if self._data:
            self._data[0] = last
            self._sift_down(0)
        return top

    def peek(self):
        """Return smallest item without removing. O(1)."""
        return None if self.is_empty() else self._data[0]

    def is_empty(self):
        return len(self._data) == 0

    def size(self):
        return len(self._data)

    def _sift_up(self, idx):
        while idx > 0:
            parent = (idx - 1) // 2
            if self._data[idx] < self._data[parent]:
                self._data[idx], self._data[parent] = self._data[parent], self._data[idx]
                idx = parent
            else:
                break

    def _sift_down(self, idx):
        n = len(self._data)
        while True:
            smallest = idx
            left = 2 * idx + 1
            right = 2 * idx + 2
            if left < n and self._data[left] < self._data[smallest]:
                smallest = left
            if right < n and self._data[right] < self._data[smallest]:
                smallest = right
            if smallest != idx:
                self._data[idx], self._data[smallest] = self._data[smallest], self._data[idx]
                idx = smallest
            else:
                break


class MaxHeap:
    """
    Binary Max-Heap implemented over a dynamic array.
    Each entry is `(priority_tuple, seq_id, item)` so comparisons never fail on dicts.
    """

    def __init__(self):
        self._data = []
        self._seq = 0

    def push(self, priority, item):
        """Insert item with given priority (higher pops first). O(log n)."""
        entry = (priority, self._seq, item)
        self._seq += 1
        self._data.append(entry)
        self._sift_up(len(self._data) - 1)

    def pop(self):
        """Remove and return `(priority, item)` with highest priority. O(log n)."""
        if self.is_empty():
            raise IndexError("Pop from empty MaxHeap")
        top = self._data[0]
        last = self._data.pop()
        if self._data:
            self._data[0] = last
            self._sift_down(0)
        return top[0], top[2]

    def peek(self):
        """Return `(priority, item)` with highest priority without removing. O(1)."""
        if self.is_empty():
            return None
        return self._data[0][0], self._data[0][2]

    def is_empty(self):
        return len(self._data) == 0

    def size(self):
        return len(self._data)

    def _sift_up(self, idx):
        while idx > 0:
            parent = (idx - 1) // 2
            if self._data[idx] > self._data[parent]:
                self._data[idx], self._data[parent] = self._data[parent], self._data[idx]
                idx = parent
            else:
                break

    def _sift_down(self, idx):
        n = len(self._data)
        while True:
            largest = idx
            left = 2 * idx + 1
            right = 2 * idx + 2
            if left < n and self._data[left] > self._data[largest]:
                largest = left
            if right < n and self._data[right] > self._data[largest]:
                largest = right
            if largest != idx:
                self._data[idx], self._data[largest] = self._data[largest], self._data[idx]
                idx = largest
            else:
                break
