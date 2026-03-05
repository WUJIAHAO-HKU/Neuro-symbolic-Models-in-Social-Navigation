from src.reasoning.rule_learner import InteractionRecord, MentalModelLearner, RuleLearner


def test_rule_learner_generates_rules(tmp_path):
    records = [
        InteractionRecord(predicate="CloseTo", confidence=0.9, human="p1", action="increase_distance", feedback=1),
        InteractionRecord(predicate="CloseTo", confidence=0.8, human="p2", action="increase_distance", feedback=1),
        InteractionRecord(predicate="CloseTo", confidence=0.4, human="p3", action="hold", feedback=0),
    ]
    learner = RuleLearner(min_support=2)
    learner.fit(records)
    rules = learner.learned_rules()
    assert rules, "should produce rule"
    assert any(rule["actions"][0]["template"].startswith("increase_distance") for rule in rules)


def test_mental_model_extracts_states():
    learner = MentalModelLearner(min_support=1, belief_threshold=0.5)
    record = InteractionRecord(predicate="MovingFast", confidence=0.7, human="p1", action="yield", feedback=1)
    from src.data_models import SymbolicPredicate

    learner.observe(SymbolicPredicate(name=record.predicate, arguments=(record.human,), confidence=record.confidence), record.action)
    learner.observe(SymbolicPredicate(name=record.predicate, arguments=(record.human,), confidence=record.confidence), record.action)
    states = learner.extract_mental_states()
    assert "MovingFast" in states
