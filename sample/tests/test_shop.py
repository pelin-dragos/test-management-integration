from pathlib import Path

import pytest
from shop import apply_coupon, stock_answers, total


@pytest.mark.requirement("TMS-2")
def test_total_adds_every_item() -> None:
    assert total([5, 7, 3]) == 15


@pytest.mark.requirement("TMS-2")
def test_total_of_an_empty_cart_is_zero() -> None:
    assert total([]) == 0


@pytest.mark.requirement("TMS-3")
def test_coupon_lowers_the_amount() -> None:
    assert apply_coupon(200, 10) == 180


@pytest.mark.requirement("TMS-3")
def test_coupon_above_100_percent_is_refused() -> None:
    with pytest.raises(ValueError, match="between 0 and 100"):
        apply_coupon(200, 101)


@pytest.mark.requirement("TMS-4")
def test_stock_service_answers(tmp_path_factory: pytest.TempPathFactory) -> None:
    marker: Path = tmp_path_factory.getbasetemp() / "stock-asked"
    assert stock_answers(marker)


@pytest.mark.requirement("TMS-4")
@pytest.mark.skip(reason="reservations are not built yet")
def test_stock_is_reserved_at_checkout() -> None: ...


def test_amounts_stay_whole_numbers() -> None:
    assert isinstance(apply_coupon(99, 33), int)
