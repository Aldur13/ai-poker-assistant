from app.advisor.decision import Action, DecisionEngine, DecisionInput


def test_call_favorable_when_equity_beats_pot_odds():
    # pot odds = to_call / (pot+to_call) = 20/100 = 20%; equity 40% clears it easily.
    engine = DecisionEngine()
    decision = engine.evaluate(DecisionInput(equity=0.40, pot=80, to_call=20))
    assert decision.recommendation in (Action.CALL, Action.RAISE)
    assert Action.CALL in decision.legal_actions
    assert Action.CHECK not in decision.legal_actions


def test_fold_when_equity_worse_than_pot_odds_and_raise_unprofitable():
    engine = DecisionEngine()
    decision = engine.evaluate(
        DecisionInput(equity=0.10, pot=20, to_call=80, opponent_fold_prob=0.05)
    )
    assert decision.recommendation == Action.FOLD


def test_check_allowed_only_when_to_call_zero():
    engine = DecisionEngine()
    no_bet = engine.evaluate(DecisionInput(equity=0.5, pot=50, to_call=0))
    assert Action.CHECK in no_bet.legal_actions
    assert Action.CALL not in no_bet.legal_actions

    facing_bet = engine.evaluate(DecisionInput(equity=0.5, pot=50, to_call=10))
    assert Action.CALL in facing_bet.legal_actions
    assert Action.CHECK not in facing_bet.legal_actions


def test_ev_fold_always_zero():
    engine = DecisionEngine()
    decision = engine.evaluate(DecisionInput(equity=0.3, pot=100, to_call=50))
    assert decision.ev_by_action["FOLD"] == 0.0


def test_confidence_in_unit_range():
    engine = DecisionEngine()
    decision = engine.evaluate(DecisionInput(equity=0.6, pot=100, to_call=20, std_error=0.01))
    assert 0.0 <= decision.confidence <= 1.0
