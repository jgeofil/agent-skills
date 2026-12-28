"""Hermetic unit tests for skills/dialogue-graph/scripts/dialogue_graph.py."""

from __future__ import annotations

import builtins
import json
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skills" / "dialogue-graph" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from dialogue_graph import Edge, Graph, Node


def test_add_node_rejects_duplicates() -> None:
    graph = Graph()
    graph.add_node(Node(id="Start", speaker="Guard", text="Halt!"))
    with pytest.raises(ValueError, match="already exists"):
        graph.add_node(Node(id="Start", speaker="Guard", text="Again!"))


def test_validate_reports_missing_nodes_and_accepts_end() -> None:
    graph = Graph()
    graph.add_node(Node(id="Start", speaker="Guard", text="Halt!"))
    graph.add_edge(Edge(source="Start", target="End", text="Leave"))
    assert graph.validate() == []

    graph.add_edge(Edge(source="Ghost", target="Missing"))
    errors = graph.validate()
    assert "Edge source 'Ghost' not found" in errors
    assert "Edge target 'Missing' not found" in errors


def test_round_trip_json_and_file_and_duplicate_rejection(tmp_path: Path) -> None:
    graph = Graph()
    graph.add_node(Node(id="Start", speaker="Guard", text="Halt!"))
    graph.add_node(Node(id="Choice1", type="choice"))
    graph.add_edge(Edge(source="Start", target="Choice1"))
    graph.add_edge(Edge(source="Choice1", target="End", text="[Lie] Pass"))

    payload = graph.to_json()
    reloaded = Graph.from_json(payload)
    assert reloaded.to_dict() == graph.to_dict()

    json_file = tmp_path / "dialogue.json"
    json_file.write_text(payload, encoding="utf-8")
    assert Graph.from_file(str(json_file)).to_dict() == graph.to_dict()

    dup_data = {
        "nodes": [{"id": "A", "text": "one"}, {"id": "A", "text": "two"}],
        "edges": [],
    }
    with pytest.raises(ValueError, match="already exists"):
        Graph.from_dict(dup_data)


def test_visualize_raises_helpful_import_error_without_graphviz(monkeypatch: pytest.MonkeyPatch) -> None:
    real_import = builtins.__import__

    def fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name == "graphviz":
            raise ImportError("no graphviz")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    monkeypatch.delitem(sys.modules, "graphviz", raising=False)

    with pytest.raises(ImportError, match="uv add graphviz"):
        Graph().visualize("out")


def test_visualize_builds_nodes_and_edges_with_mocked_digraph(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_dot = MagicMock()
    fake_dot.render.return_value = "dialogue_graph.svg"
    fake_graphviz = types.SimpleNamespace(Digraph=MagicMock(return_value=fake_dot))
    monkeypatch.setitem(sys.modules, "graphviz", fake_graphviz)

    graph = Graph()
    graph.add_node(Node(id="Start", speaker="Guard", text="Halt right there!"))
    graph.add_node(Node(id="Choice1", type="choice"))
    graph.add_edge(Edge(source="Start", target="Choice1"))
    graph.add_edge(Edge(source="Choice1", target="End", text="[Lie] Pass"))
    graph.add_edge(Edge(source="Choice1", target="End", text="Walk away"))

    output_path = graph.visualize("dialogue_graph", format="svg")
    assert output_path == "dialogue_graph.svg"
    fake_dot.node.assert_any_call(
        "Choice1", "Choice1", shape="diamond", style="filled", fillcolor="lightblue", width="1.5"
    )
    fake_dot.node.assert_any_call(
        "End", "END", shape="doublecircle", style="filled", fillcolor="lightgray", width="0.8"
    )
    fake_dot.edge.assert_any_call(
        "Choice1", "End", label="[Lie] Pass", color="darkblue", fontcolor="darkblue", style="bold"
    )
    fake_dot.edge.assert_any_call("Choice1", "End", label="Walk away", color="gray40", fontcolor="gray40")
    fake_dot.render.assert_called_once_with("dialogue_graph", cleanup=True)
    assert json.loads(graph.to_json())["nodes"][0]["id"] == "Start"
