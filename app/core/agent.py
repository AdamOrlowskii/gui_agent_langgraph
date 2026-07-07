from __future__ import annotations

from langgraph.graph import StateGraph, END
from pydantic import TypeAdapter, ValidationError

from app.actions.schemas import ActionUnion
from app.actions.tools import ActionExecutor
from app.core.state import AgentState
from app.core.builtin_planner import maybe_plan_builtin
from app.llm.ollama_client import OllamaClient
from app.perception.pipeline import HybridPerceptionPipeline
from app.utils.config import Settings
from app.utils.scaling import map_model_to_screen
from app.utils.trace import TraceLogger


class GUIAgent:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.executor = ActionExecutor(settings.dry_run, settings.action_delay)
        self.llm = OllamaClient(settings.model, settings.ollama_base_url)
        self.perception = HybridPerceptionPipeline(
            settings.screenshot_max_side,
            settings.jpeg_quality,
            settings.structural_confidence_threshold,
            tesseract_cmd=settings.tesseract_cmd,
        )
        self.trace = TraceLogger(settings.trace_path)
        self.graph = self._build_graph()
        self.action_adapter = TypeAdapter(ActionUnion)

    def _build_graph(self):
        g = StateGraph(AgentState)
        g.add_node("observe", self.observe)
        g.add_node("plan", self.plan)
        g.add_node("act", self.act)
        g.set_entry_point("observe")
        g.add_edge("observe", "plan")
        g.add_edge("plan", "act")
        g.add_conditional_edges(
            "act",
            self.route_after_action,
            {
                "continue": "observe",
                "end": END,
            },
        )
        return g.compile()

    async def run(self, goal: str) -> str:
        init: AgentState = {
            "goal": goal,
            "step": 1,
            "max_steps": self.settings.max_steps,
            "mode": self.settings.mode,
            "history": [],
            "done": False,
            "final_message": "",
            "stagnation_count": 0,
            "last_screen_hash": None,
            "planner_used": None,
        }
        out = await self.graph.ainvoke(init)
        return out.get("final_message", "No final message")

    async def observe(self, state: AgentState) -> AgentState:
        if state["step"] > state["max_steps"]:
            return {
                **state,
                "done": True,
                "final_message": "Stopped: max steps reached.",
            }

        bundle = await self.perception.observe()

        self.trace.log(
            "SCREEN_CAPTURED",
            {
                "step": state["step"],
                "screen_hash": bundle.image_hash,
            },
        )

        self.trace.log(
            "PERCEPTION_READY",
            {
                "step": state["step"],
                "strategy": bundle.strategy,
                "confidence": bundle.structural.confidence,
                "active_window": bundle.structural.active_window,
                "element_count": len(bundle.structural.elements),
            },
        )

        stagnation = (
            state["stagnation_count"] + 1
            if state.get("last_screen_hash") == bundle.image_hash
            else 0
        )

        if stagnation >= self.settings.stagnation_limit:
            self.trace.log(
                "STAGNATION",
                {
                    "step": state["step"],
                    "count": stagnation,
                },
            )

        return {
            **state,
            "observation": {"bundle": bundle},
            "stagnation_count": stagnation,
            "last_screen_hash": bundle.image_hash,
        }

    async def plan(self, state: AgentState) -> AgentState:
        bundle = state["observation"]["bundle"]
        goal = state["goal"]
        history = state["history"]

        # ============================================================
        # 1) BUILTIN PLANNER FIRST
        # ============================================================
        # Dla prostych tasków typu:
        # - open notepad and type hello world
        # - open calculator
        # - open paint
        # - open vs code
        #
        # NIE pytamy od razu vision modelu, bo to właśnie powodowało
        # losowe klikanie / wpisywanie tekstu w search box.
        # ============================================================
        builtin_plan = maybe_plan_builtin(
            goal=goal,
            history=history,
            active_window=bundle.structural.active_window or "",
        )
        if builtin_plan is not None:
            self.trace.log(
                "ACTION_SELECTED",
                {
                    "step": state["step"],
                    "planner": "builtin",
                    "llm_output": builtin_plan,
                },
            )
            return {
                **state,
                "llm_output": builtin_plan,
                "planner_used": "builtin",
            }

        # ============================================================
        # 2) FALLBACK: structural / vision planner
        # ============================================================
        mode = state["mode"]
        force_vision = (
            mode == "vision"
            or state["stagnation_count"] >= self.settings.stagnation_limit
        )

        if mode == "structural" or (
            bundle.strategy == "structural" and not force_vision and mode != "vision"
        ):
            structural_json = bundle.structural.model_dump_json(indent=2)
            out = await self.llm.plan_structural(
                goal,
                history,
                structural_json,
            )
            planner = "structural"
        else:
            hint = ""
            if bundle.structural.elements:
                hint = (
                    "Structural hints exist. Prefer element ids when they clearly match the goal. "
                    "If you do not know a valid element_id, use click(x,y) instead of inventing one."
                )

            out = await self.llm.plan_vision(
                goal,
                history,
                bundle.som_image_bytes or bundle.image_bytes,
                structural_hint=hint,
            )
            planner = "vision"

        self.trace.log(
            "ACTION_SELECTED",
            {
                "step": state["step"],
                "planner": planner,
                "llm_output": out,
            },
        )

        return {
            **state,
            "llm_output": out,
            "planner_used": planner,
        }

    async def act(self, state: AgentState) -> AgentState:
        raw_action = state["llm_output"].get("action", {})
        thought = state["llm_output"].get("thought", "")
        action = None

        # ============================================================
        # 1) Walidacja schematu akcji
        # ============================================================
        try:
            action = self.action_adapter.validate_python(raw_action)
        except ValidationError as e:
            if self.settings.retry_invalid_action_once:
                repaired = await self.llm.repair_action(raw_action, str(e))
                raw_action = repaired.get("action", raw_action)
                thought = repaired.get("thought", thought)

                try:
                    action = self.action_adapter.validate_python(raw_action)
                except ValidationError as e2:
                    result = f"Invalid action schema after repair: {e2}"
                    self.trace.log(
                        "ACTION_EXECUTED",
                        {
                            "step": state["step"],
                            "tool": "invalid",
                            "result": result,
                        },
                    )
                    hist = state["history"] + [
                        {
                            "step": state["step"],
                            "thought": thought,
                            "action": raw_action,
                            "result": result,
                        }
                    ]
                    return {
                        **state,
                        "history": hist,
                        "step": state["step"] + 1,
                    }
            else:
                result = f"Invalid action schema: {e}"
                self.trace.log(
                    "ACTION_EXECUTED",
                    {
                        "step": state["step"],
                        "tool": "invalid",
                        "result": result,
                    },
                )
                hist = state["history"] + [
                    {
                        "step": state["step"],
                        "thought": thought,
                        "action": raw_action,
                        "result": result,
                    }
                ]
                return {
                    **state,
                    "history": hist,
                    "step": state["step"] + 1,
                }

        bundle = state["observation"]["bundle"]
        result = "No-op"

        # ============================================================
        # 2) FINISH
        # ============================================================
        if action.tool == "finish":
            self.trace.log(
                "AGENT_FINISHED",
                {
                    "step": state["step"],
                    "message": action.message,
                },
            )
            hist = state["history"] + [
                {
                    "step": state["step"],
                    "thought": thought,
                    "action": raw_action,
                    "result": action.message,
                }
            ]
            return {
                **state,
                "history": hist,
                "done": True,
                "final_message": action.message,
            }

        # ============================================================
        # 3) Wykonanie poprawnych akcji
        # ============================================================
        if action.tool == "click":
            sx, sy = map_model_to_screen(action.x, action.y, bundle.screen_meta)
            result = await self.executor.click(sx, sy)

        elif action.tool == "click_element":
            # UWAGA:
            # click_element ma działać TYLKO po numeric element_id istniejącym
            # w aktualnej obserwacji. Żadnych fallbacków typu wpisz nazwę elementu.
            el = next(
                (e for e in bundle.structural.elements if e.id == action.element_id),
                None,
            )
            if not el:
                result = f"Element {action.element_id} not found"
            else:
                x1, y1, x2, y2 = el.bbox
                cx = (x1 + x2) // 2
                cy = (y1 + y2) // 2
                result = await self.executor.click(cx, cy)

        elif action.tool == "type_text":
            result = await self.executor.type_text(action.text)

        elif action.tool == "type_into_element":
            el = next(
                (e for e in bundle.structural.elements if e.id == action.element_id),
                None,
            )
            if not el:
                result = f"Element {action.element_id} not found"
            else:
                x1, y1, x2, y2 = el.bbox
                cx = (x1 + x2) // 2
                cy = (y1 + y2) // 2
                await self.executor.click(cx, cy)
                result = await self.executor.type_text(action.text)

        elif action.tool == "press_key":
            result = await self.executor.press_key(action.key)

        elif action.tool == "hotkey":
            result = await self.executor.hotkey(action.keys)

        elif action.tool == "wait":
            result = await self.executor.wait(action.seconds)

        else:
            # Nie powinno się zdarzyć po walidacji, ale zostawiam twardy fallback.
            result = f"Unsupported action tool: {getattr(action, 'tool', 'unknown')}"

        self.trace.log(
            "ACTION_EXECUTED",
            {
                "step": state["step"],
                "tool": action.tool,
                "result": result,
            },
        )

        hist = state["history"] + [
            {
                "step": state["step"],
                "thought": thought,
                "action": raw_action,
                "result": result,
            }
        ]

        return {
            **state,
            "history": hist,
            "step": state["step"] + 1,
        }

    def route_after_action(self, state: AgentState) -> str:
        return "end" if state.get("done") else "continue"
