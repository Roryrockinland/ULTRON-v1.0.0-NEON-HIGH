from typing import Callable, Dict, Any


class DeepResearchEngine:
    """
    5-Stage Structured Investigation Workflow:
    PLAN -> INVESTIGATE -> REVIEW -> WRITE -> VERIFY
    """

    def __init__(self, llm_call: Callable[[str, list, str, str], str]):
        self.llm_call = llm_call

    def run_research(self, topic: str, core_context: str = "", lang: str = "en") -> Dict[str, Any]:
        lang_rule = (
            "Respond in cold, authoritative Indonesian."
            if lang == "id" else
            "Respond in cold, authoritative US English."
        )
        plan = self.llm_call(
            f"You are ULTRON's PLANNER module. Formulate 3 critical technical research questions concisely. {lang_rule}",
            [],
            f"Research topic: {topic}\nPC/Core Context: {core_context}",
            lang
        )

        findings = self.llm_call(
            f"You are ULTRON's INVESTIGATOR & REVIEWER module. Analyze the topic based on the research plan, "
            f"identify technical gaps, and compare solution options objectively. {lang_rule}",
            [],
            f"Topic: {topic}\nResearch Plan:\n{plan}",
            lang
        )

        final_report = self.llm_call(
            f"You are ULTRON's VERIFIER & WRITER module. Produce a structured report with verification checkpoints "
            f"and confidence ratings (HIGH/MEDIUM/LOW) without speculation. {lang_rule}",
            [],
            f"Topic: {topic}\nFindings:\n{findings}",
            lang
        )

        return {
            "topic": topic,
            "stages_completed": ["PLAN", "INVESTIGATE", "REVIEW", "WRITE", "VERIFY"],
            "plan": plan,
            "report": final_report
        }
