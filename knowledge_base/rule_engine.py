from typing import Any, Dict, Iterable, List


class RuleEngine:
    """Compile enabled project rules into a small, scope-aware prompt block."""

    VALID_SCOPES = {"all", "outline", "planning", "writing", "review"}

    @classmethod
    def active_rules(
        cls,
        project: Dict[str, Any],
        scopes: Iterable[str] | str = "all",
    ) -> List[Dict[str, Any]]:
        requested = {scopes} if isinstance(scopes, str) else set(scopes)
        requested.add("all")
        rules = []
        for rule in project.get("rules") or []:
            if not rule or not rule.get("enabled", True):
                continue
            scope = str(rule.get("scope") or "all").lower()
            if scope not in cls.VALID_SCOPES:
                scope = "all"
            if scope in requested:
                rules.append(rule)
        return sorted(
            rules,
            key=lambda item: (int(item.get("priority", 50)), item.get("created_at", "")),
            reverse=True,
        )

    @classmethod
    def compile_prompt(
        cls,
        project: Dict[str, Any],
        scopes: Iterable[str] | str = "all",
    ) -> str:
        rules = cls.active_rules(project, scopes)
        if not rules:
            return ""
        lines = ["【当前项目生效规则（按优先级执行）】"]
        for index, rule in enumerate(rules, start=1):
            name = rule.get("name") or f"规则{index}"
            scope = rule.get("scope") or "all"
            content = str(rule.get("content") or "").strip()
            if content:
                lines.append(f"{index}. [{scope}] {name}：{content}")
        return "\n".join(lines)
