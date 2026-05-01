import json

import streamlit as st

from agent_guard import AgentGuard


APP_TITLE = "AgentGuard"


def estimate_tokens(text: str) -> int:
    """Small UI estimate: about four characters per token."""
    return max(1, len(text) // 4) if text else 0


def get_guard() -> AgentGuard:
    if "guard" not in st.session_state:
        st.session_state.guard = AgentGuard()
    return st.session_state.guard


def dot_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def render_graph(guard: AgentGuard) -> str:
    lines = [
        "digraph {",
        '  bgcolor="transparent";',
        '  rankdir="LR";',
        '  node [shape="box", style="rounded,filled", fillcolor="#f8fafc", color="#475569"];',
        '  edge [color="#64748b"];',
    ]

    for state_name in guard.nodes:
        escaped_state = dot_escape(state_name)
        lines.append(f'  "{escaped_state}" [label="{escaped_state}"];')

    for source, targets in guard.adjacency_list.items():
        for target in targets:
            lines.append(f'  "{dot_escape(source)}" -> "{dot_escape(target)}";')

    lines.append("}")
    return "\n".join(lines)


def handle_submission(guard: AgentGuard, thought: str) -> None:
    raw_text = thought.strip()
    if not raw_text:
        st.warning("Enter a thought or action before submitting.")
        return

    data = {"raw": raw_text}

    try:
        minified = guard.minify_json(raw_text)
    except (json.JSONDecodeError, ValueError):
        minified = None
    else:
        minified_text = json.dumps(minified, separators=(",", ":"))
        saved = max(0, estimate_tokens(raw_text) - estimate_tokens(minified_text))
        st.session_state.tokens_saved += saved
        data["minified"] = minified

    guard.add_node(raw_text, data)


def optimize_payload(guard: AgentGuard, raw_json: str) -> tuple[str, float]:
    minified = guard.minify_json(raw_json)
    minified_text = json.dumps(minified, separators=(",", ":"))
    original_length = len(raw_json)

    if original_length == 0:
        return minified_text, 0.0

    reduction = max(0, original_length - len(minified_text))
    reduction_percent = (reduction / original_length) * 100
    return minified_text, reduction_percent


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, layout="wide")

    if "tokens_saved" not in st.session_state:
        st.session_state.tokens_saved = 0
    if "current_thought" not in st.session_state:
        st.session_state.current_thought = ""
    if "optimized_payload" not in st.session_state:
        st.session_state.optimized_payload = ""
    if "payload_reduction" not in st.session_state:
        st.session_state.payload_reduction = 0.0

    guard = get_guard()

    st.sidebar.header("Configuration")
    loop_threshold = st.sidebar.slider(
        "Loop detection threshold",
        min_value=2,
        max_value=10,
        value=2,
        help="Minimum number of times a state must appear before a detected cycle is treated as repetitive.",
    )
    with st.sidebar.expander("Documentation"):
        st.markdown(
            """
            This tool is a Middleware Optimizer for AI Agents.

            - **Cycle Detection:** Prevents "infinite loops" in agent reasoning using graph theory.
            - **Payload Optimization:** Reduces token costs by stripping metadata from API responses.
            - **Traceability:** Provides a visual Graph of Thought for debugging.
            """
        )

    with st.sidebar.expander("How to Use"):
        st.markdown(
            """
            - Enter each agent thought or action in the main input area.
            - Click **Submit** to add it to the logic path.
            - Repeating a prior state creates an edge back to that state, making loops visible.
            - Adjust the loop detection threshold to decide how many repeats count as a repetitive loop.
            - Use **Clear Logic Path** when you want to start a fresh trace.
            - Paste API JSON into **Payload Optimizer** and click **Minify Payload** to remove nulls, IDs, and timestamps.
            """
        )

    st.title(APP_TITLE)
    st.markdown(
        """
        Example: submit `Plan task`, then `Call tool`, then `Plan task` again.
        AgentGuard will draw the path and flag the repeated state as a potential reasoning loop.
        """
    )

    total_nodes, tokens_saved = st.columns(2)
    total_nodes.metric("Total Nodes", len(guard.state_history))
    tokens_saved.metric("Tokens Saved", st.session_state.tokens_saved)

    if guard.has_repetitive_loop(loop_threshold):
        st.error("Repetitive loop detected.")
    elif guard.has_cycle():
        st.warning("Cycle detected, but it is below the configured threshold.")
    else:
        st.success("No repetitive loop detected.")

    input_column, graph_column = st.columns(2)

    with input_column:
        st.subheader("Current Agent Thought/Action")
        thought = st.text_area(
            "Current Agent Thought/Action",
            key="current_thought",
            height=160,
            label_visibility="collapsed",
            placeholder="Describe the agent's next thought or action. JSON is accepted too.",
        )

        if st.button("Submit", type="primary", use_container_width=True):
            handle_submission(guard, thought)
            st.rerun()

    with graph_column:
        st.subheader("Agent Logic Path")
        if st.button("Clear Logic Path", use_container_width=True):
            st.session_state.guard = AgentGuard()
            st.rerun()

        if guard.nodes:
            st.graphviz_chart(render_graph(guard), use_container_width=True)
        else:
            st.info("Submit a thought or action to start the path.")

    st.divider()
    st.subheader("Payload Optimizer")

    raw_payload_column, minified_payload_column = st.columns(2)

    with raw_payload_column:
        raw_payload = st.text_area(
            "Messy JSON",
            height=280,
            placeholder='{\n  "id": "run_123",\n  "timestamp": "2026-04-30T19:00:00Z",\n  "thought": "Check tool result",\n  "debug": null\n}',
        )

        if st.button("Minify Payload", use_container_width=True):
            try:
                optimized_payload, payload_reduction = optimize_payload(guard, raw_payload)
            except (json.JSONDecodeError, ValueError) as error:
                st.session_state.optimized_payload = ""
                st.session_state.payload_reduction = 0.0
                st.error(f"Invalid JSON payload: {error}")
            else:
                st.session_state.optimized_payload = optimized_payload
                st.session_state.payload_reduction = payload_reduction

    with minified_payload_column:
        st.text_area(
            f"Minified ({st.session_state.payload_reduction:.1f}% character reduction)",
            value=st.session_state.optimized_payload,
            height=280,
            disabled=True,
        )


if __name__ == "__main__":
    main()
