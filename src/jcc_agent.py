from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Tuple


# 金铲铲（S9+ 常见）英雄池总量，可按赛季配置覆盖
DEFAULT_POOL_BY_COST: Dict[int, int] = {
    1: 29,
    2: 22,
    3: 18,
    4: 10,
    5: 9,
}


@dataclass
class UnitState:
    """棋子状态：名称、费用、星级、数量。"""

    name: str
    cost: int
    stars: int
    copies: int


@dataclass
class PlayerState:
    """单个对手信息快照。"""

    name: str
    hp: int
    level: int
    units: List[UnitState] = field(default_factory=list)
    traits: Dict[str, int] = field(default_factory=dict)


@dataclass
class DesiredComp:
    """你想玩的阵容：棋子目标数量 + 羁绊优先级。"""

    desired_units: Dict[str, int]
    desired_traits: Dict[str, int] = field(default_factory=dict)


class ChampionPoolTracker:
    """根据全场已拿棋子估算英雄池剩余数量。"""

    def __init__(self, pool_by_cost: Dict[int, int] | None = None) -> None:
        self.pool_by_cost = dict(pool_by_cost or DEFAULT_POOL_BY_COST)

    def estimate_remaining(
        self,
        observed_players: List[PlayerState],
        unit_cost_lookup: Dict[str, int],
    ) -> Dict[str, int]:
        """返回每张棋子的剩余数量估算。"""
        taken_by_name: Dict[str, int] = {}

        for player in observed_players:
            for unit in player.units:
                taken_by_name[unit.name] = taken_by_name.get(unit.name, 0) + unit.copies

        remaining: Dict[str, int] = {}
        for unit_name, cost in unit_cost_lookup.items():
            total = self.pool_by_cost[cost]
            taken = taken_by_name.get(unit_name, 0)
            remaining[unit_name] = max(total - taken, 0)

        return remaining


class PowerAnalyzer:
    """粗粒度战力评估：星级、费用、羁绊、人口。"""

    @staticmethod
    def player_power(player: PlayerState) -> float:
        base = 0.0

        for unit in player.units:
            star_multiplier = {1: 1.0, 2: 2.2, 3: 4.0}.get(unit.stars, 1.0)
            base += unit.cost * unit.copies * star_multiplier

        trait_bonus = sum((value - 1) * 2.0 for value in player.traits.values() if value >= 2)
        level_bonus = player.level * 1.5
        hp_stability = player.hp * 0.05

        return base + trait_bonus + level_bonus + hp_stability

    def rank_lobby(self, observed_players: List[PlayerState]) -> List[Tuple[str, float]]:
        scores = [(p.name, self.player_power(p)) for p in observed_players]
        return sorted(scores, key=lambda x: x[1], reverse=True)


class RecommendationEngine:
    """根据目标阵容、剩余池子、对局强度给出建议。"""

    def next_actions(
        self,
        my_comp: DesiredComp,
        remaining_pool: Dict[str, int],
        lobby_ranking: List[Tuple[str, float]],
    ) -> List[str]:
        suggestions: List[str] = []

        contested_units = []
        for unit, need in my_comp.desired_units.items():
            left = remaining_pool.get(unit, 0)
            if left < need:
                contested_units.append((unit, left, need))

        if contested_units:
            text = "、".join([f"{u}(剩{l}/需{n})" for u, l, n in contested_units])
            suggestions.append(f"核心卡被卡池竞争：{text}。建议提前D牌或准备转阵。")
        else:
            suggestions.append("核心卡池较健康，可按节奏上人口后再D牌。")

        if lobby_ranking:
            strongest_name, strongest_score = lobby_ranking[0]
            suggestions.append(
                f"当前最强对手是 {strongest_name}（战力分 {strongest_score:.1f}），"
                "建议优先补前排坦度与关键控制。"
            )

        # 简单羁绊建议
        if my_comp.desired_traits:
            trait_tip = "、".join([f"{k}{v}" for k, v in my_comp.desired_traits.items()])
            suggestions.append(f"优先补齐羁绊节点：{trait_tip}。")

        return suggestions


if __name__ == "__main__":
    # 示例：可替换为实时采集到的对局信息
    players = [
        PlayerState(
            name="player_A",
            hp=76,
            level=7,
            units=[UnitState("Aatrox", 4, 2, 3), UnitState("Taric", 4, 1, 1)],
            traits={"征服者": 4, "壁垒": 2},
        ),
        PlayerState(
            name="player_B",
            hp=54,
            level=7,
            units=[UnitState("Aatrox", 4, 1, 1), UnitState("Aphelios", 4, 2, 3)],
            traits={"巨神峰": 3, "枪手": 2},
        ),
    ]

    my_plan = DesiredComp(
        desired_units={"Aatrox": 6, "Taric": 3, "Aphelios": 3},
        desired_traits={"征服者": 6, "壁垒": 2},
    )

    # 实战中应由版本数据库维护完整映射
    cost_map = {"Aatrox": 4, "Taric": 4, "Aphelios": 4}

    tracker = ChampionPoolTracker()
    remaining = tracker.estimate_remaining(players, cost_map)

    analyzer = PowerAnalyzer()
    ranking = analyzer.rank_lobby(players)

    recommender = RecommendationEngine()
    actions = recommender.next_actions(my_plan, remaining, ranking)

    print("=== Lobby 战力排行 ===")
    for name, score in ranking:
        print(f"{name}: {score:.2f}")

    print("\n=== 英雄池剩余估算 ===")
    for unit, left in remaining.items():
        print(f"{unit}: {left}")

    print("\n=== 建议 ===")
    for s in actions:
        print(f"- {s}")
