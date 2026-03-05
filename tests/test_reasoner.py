from pathlib import Path

from src.data_models import AgentState, SocialContext, SymbolicPredicate
from src.reasoning.social_reasoner import SocialReasoner


def test_reasoner_generates_intentions(tmp_path):
    rule_path = Path('src/config/social_rules.yaml')
    reasoner = SocialReasoner(rule_path)
    robot = AgentState(agent_id='robot', position=(0, 0), velocity=(0, 0))
    human = AgentState(agent_id='human', position=(0.5, 0.5), velocity=(1, 0))
    predicate = SymbolicPredicate('CloseTo', ('robot', 'human'), confidence=0.8)
    context = SocialContext(
        timestamp=0.0,
        robot=robot,
        humans={'human': human},
        predicates=[predicate],
        mental_models={},
    )
    mental = reasoner.infer(context)
    assert 'human' in mental
    assert any('buffer' in intent for intent in mental['human'].intentions.values())
