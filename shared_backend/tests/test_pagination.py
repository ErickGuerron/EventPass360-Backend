import pytest
from eventpass_common.errors import BadRequestError
from eventpass_common.pagination import Page, PageRequest, parse_page_request


def test_defaults_are_applied_when_parameters_are_absent():
    assert parse_page_request(None, None) == PageRequest(page=1, page_size=20)


def test_offset_and_has_next_are_consistent():
    request = parse_page_request("3", "10")
    page = Page(items=(), total=25, page=request.page, page_size=request.page_size)

    assert request.offset == 20
    assert page.has_next is False
    assert Page(items=(), total=31, page=3, page_size=10).has_next is True


@pytest.mark.parametrize(
    ("page", "page_size"),
    [("0", None), ("-1", None), ("abc", None), (None, "0"), (None, "101"), (None, "x")],
)
def test_out_of_range_parameters_are_bad_requests(page, page_size):
    with pytest.raises(BadRequestError):
        parse_page_request(page, page_size)
