import json
from collections import defaultdict
from typing import Any


class AgentGuard:
    """Track agent states as a directed graph and detect repeated loops."""

    METADATA_KEYS = {"id", "timestamp"}

    def __init__(self) -> None:
        self.nodes: dict[str, Any] = {}
        self.adjacency_list: dict[str, list[str]] = defaultdict(list)
        self.previous_state: str | None = None
        self.state_history: list[str] = []

    def add_node(self, state_name: str, data: Any) -> None:
        """Add a state and connect the previous state to it."""
        if not state_name:
            raise ValueError("state_name must be a non-empty string")

        self.nodes[state_name] = data
        self.adjacency_list.setdefault(state_name, [])

        if self.previous_state is not None:
            self.adjacency_list[self.previous_state].append(state_name)

        self.previous_state = state_name
        self.state_history.append(state_name)

    def has_cycle(self) -> bool:
        """Return True when the state graph contains a cycle."""
        visited: set[str] = set()
        recursion_stack: set[str] = set()

        def dfs(state: str) -> bool:
            visited.add(state)
            recursion_stack.add(state)

            for next_state in self.adjacency_list.get(state, []):
                if next_state not in visited:
                    if dfs(next_state):
                        return True
                elif next_state in recursion_stack:
                    return True

            recursion_stack.remove(state)
            return False

        return any(dfs(state) for state in self.adjacency_list if state not in visited)

    def has_repetitive_loop(self, threshold: int = 2) -> bool:
        """Return True when a cycle exists and a state repeats at least threshold times."""
        if threshold < 2:
            threshold = 2

        if not self.has_cycle():
            return False

        return any(self.state_history.count(state) >= threshold for state in set(self.state_history))

    def minify_json(self, raw_json: str) -> dict[str, Any]:
        """Parse JSON and remove null values plus token-heavy metadata keys."""
        parsed = json.loads(raw_json)

        if not isinstance(parsed, dict):
            raise ValueError("raw_json must decode to a JSON object")

        return self._prune_json(parsed)

    def _prune_json(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {
                key: self._prune_json(item)
                for key, item in value.items()
                if item is not None and key not in self.METADATA_KEYS
            }

        if isinstance(value, list):
            return [self._prune_json(item) for item in value if item is not None]

        return value
