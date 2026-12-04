from collections import OrderedDict
from threading import RLock

class LRUCache:

    def __init__(self, capacity=100, max_size=None):
        if max_size is not None:
            capacity = max_size

        if capacity < 1:
            raise ValueError("Capacity must be at least 1")

        self.capacity = capacity
        self.max_size = capacity
        self.cache = OrderedDict()
        self.lock = RLock()

    def get(self, key):
        with self.lock:
            if key not in self.cache:
                return None
            self.cache.move_to_end(key)
            return self.cache[key]

    def put(self, key, value):
        with self.lock:
            self.cache[key] = value
            self.cache.move_to_end(key)

            if len(self.cache) > self.capacity:
                self.cache.popitem(last=False)

    def invalidate(self, key):
        with self.lock:
            self.cache.pop(key, None)

    def clear(self):
        with self.lock:
            self.cache.clear()

    def size(self):
        with self.lock:
            return len(self.cache)

    def __len__(self):
        return self.size()

book_cache = LRUCache(capacity=100)
