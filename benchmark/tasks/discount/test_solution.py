import pytest
from solution import final_price

@pytest.mark.parametrize('p,d,out',[(100,0,100),(100,20,80),(100,100,0),(19.99,10,17.99),(0,50,0)])
def test_discount(p,d,out): assert final_price(p,d)==out

@pytest.mark.parametrize('p,d',[(-1,20),(10,-1),(10,101)])
def test_invalid_range(p,d):
    with pytest.raises(ValueError): final_price(p,d)

def test_invalid_type():
    with pytest.raises(TypeError): final_price('100',20)
