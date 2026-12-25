from agent.models import MockBackend, MOCK_SOLUTIONS

def test_first_attempt_is_incorrect():
    b=MockBackend()
    assert b.generate('temperature','',0) != MOCK_SOLUTIONS['temperature']

def test_repair_uses_correct_solution():
    b=MockBackend()
    assert b.generate('discount','',1) == MOCK_SOLUTIONS['discount']
