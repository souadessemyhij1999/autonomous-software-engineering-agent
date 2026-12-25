import pytest
from solution import classify_temperature

@pytest.mark.parametrize('temp,expected', [(-10,'freezing'),(-0.1,'freezing'),(0,'normal'),(25,'normal'),(39.99,'normal'),(40,'overheat'),(99,'overheat')])
def test_boundaries(temp,expected):
    assert classify_temperature(temp)==expected

@pytest.mark.parametrize('bad',[None,'20',True,False])
def test_bad_input(bad):
    with pytest.raises(TypeError): classify_temperature(bad)
