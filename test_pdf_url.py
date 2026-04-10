"""Regression tests for ArxivPaper.pdf_url property.

These tests cover the fix from commits 89daf41 and 885b2ca which ensured
that pdf_url can be obtained from multiple sources:
  1. Directly from _paper.pdf_url (normal case)
  2. Constructed from _paper.links when pdf_url is None
  3. Fallback to arxiv_id-based URL when both pdf_url and links are None
Additionally, the constructed URL is assigned back to _paper.pdf_url
so that downstream PDF downloading works correctly (Issue #119).
"""

from unittest.mock import MagicMock
import arxiv
from paper import ArxivPaper


def _make_mock_paper(
    entry_id: str = "https://arxiv.org/abs/2401.12345v1",
    pdf_url=None,
    links=None,
):
    """Create a mock arxiv.Result with the given pdf_url and links."""
    mock = MagicMock(spec=arxiv.Result)
    mock.entry_id = entry_id
    mock.pdf_url = pdf_url
    mock.links = links
    mock.get_short_id.return_value = entry_id.split("arxiv.org/abs/")[-1]
    mock.title = "Test Paper"
    mock.summary = "Test summary"
    mock.authors = []
    return mock


class TestPdfUrlDirectlyAvailable:
    """Test cases when pdf_url is directly available on the arxiv.Result."""

    def test_returns_direct_pdf_url(self):
        mock = _make_mock_paper(pdf_url="https://arxiv.org/pdf/2401.12345v1")
        paper = ArxivPaper(mock)
        assert paper.pdf_url == "https://arxiv.org/pdf/2401.12345v1"

    def test_does_not_overwrite_existing_pdf_url(self):
        mock = _make_mock_paper(pdf_url="https://arxiv.org/pdf/2401.12345v1")
        paper = ArxivPaper(mock)
        _ = paper.pdf_url
        # The original pdf_url on _paper should remain unchanged
        assert mock.pdf_url == "https://arxiv.org/pdf/2401.12345v1"


class TestPdfUrlConstructedFromLinks:
    """Test cases when pdf_url is None but links are available.

    This was the primary bug scenario: the arxiv library's parser sometimes
    fails to extract pdf_url when the link title doesn't match 'pdf' exactly,
    but the links list still contains a usable abs URL.
    """

    def test_constructs_pdf_url_from_abs_link(self):
        link = MagicMock()
        link.href = "https://arxiv.org/abs/2401.12345v1"
        mock = _make_mock_paper(pdf_url=None, links=[link])
        paper = ArxivPaper(mock)
        assert paper.pdf_url == "https://arxiv.org/pdf/2401.12345v1"

    def test_assigns_constructed_url_back_to_paper(self):
        """Regression for Issue #119: pdf_url must be assigned back to
        _paper.pdf_url so that _paper.download_source() works correctly."""
        link = MagicMock()
        link.href = "https://arxiv.org/abs/2401.12345v1"
        mock = _make_mock_paper(pdf_url=None, links=[link])
        paper = ArxivPaper(mock)
        _ = paper.pdf_url
        assert mock.pdf_url == "https://arxiv.org/pdf/2401.12345v1"

    def test_constructs_from_link_with_version_suffix(self):
        link = MagicMock()
        link.href = "https://arxiv.org/abs/2312.00001v2"
        mock = _make_mock_paper(
            entry_id="https://arxiv.org/abs/2312.00001v2",
            pdf_url=None,
            links=[link],
        )
        paper = ArxivPaper(mock)
        assert paper.pdf_url == "https://arxiv.org/pdf/2312.00001v2"

    def test_uses_first_link_when_multiple_links_present(self):
        link1 = MagicMock()
        link1.href = "https://arxiv.org/abs/2401.12345v1"
        link2 = MagicMock()
        link2.href = "https://arxiv.org/html/2401.12345v1"
        mock = _make_mock_paper(pdf_url=None, links=[link1, link2])
        paper = ArxivPaper(mock)
        assert paper.pdf_url == "https://arxiv.org/pdf/2401.12345v1"


class TestPdfUrlFallbackToArxivId:
    """Test cases when both pdf_url and links are None.

    The fallback constructs a PDF URL from the arxiv_id.
    """

    def test_fallback_url_from_arxiv_id(self):
        mock = _make_mock_paper(pdf_url=None, links=None)
        paper = ArxivPaper(mock)
        assert paper.pdf_url == "https://arxiv.org/pdf/2401.12345.pdf"

    def test_fallback_assigns_url_back_to_paper(self):
        """Regression for Issue #119: even the fallback URL must be assigned
        back to _paper.pdf_url for download_source() to work."""
        mock = _make_mock_paper(pdf_url=None, links=None)
        paper = ArxivPaper(mock)
        _ = paper.pdf_url
        assert mock.pdf_url == "https://arxiv.org/pdf/2401.12345.pdf"

    def test_fallback_strips_version_from_arxiv_id(self):
        """The arxiv_id property strips version suffixes (e.g., v1),
        so the fallback URL should not contain version info."""
        mock = _make_mock_paper(
            entry_id="https://arxiv.org/abs/2401.99999v3",
            pdf_url=None,
            links=None,
        )
        mock.get_short_id.return_value = "2401.99999v3"
        paper = ArxivPaper(mock)
        # arxiv_id strips version suffix via re.sub(r'v\d+$', ...)
        assert paper.pdf_url == "https://arxiv.org/pdf/2401.99999.pdf"


class TestPdfUrlConsistency:
    """Test that repeated access returns consistent results."""

    def test_repeated_access_returns_same_url(self):
        link = MagicMock()
        link.href = "https://arxiv.org/abs/2401.12345v1"
        mock = _make_mock_paper(pdf_url=None, links=[link])
        paper = ArxivPaper(mock)
        first = paper.pdf_url
        second = paper.pdf_url
        assert first == second

    def test_second_access_uses_assigned_pdf_url(self):
        """After the first access assigns pdf_url back to _paper, subsequent
        accesses should take the fast path via _paper.pdf_url != None."""
        link = MagicMock()
        link.href = "https://arxiv.org/abs/2401.12345v1"
        mock = _make_mock_paper(pdf_url=None, links=[link])
        paper = ArxivPaper(mock)
        _ = paper.pdf_url
        # Now _paper.pdf_url is set; second access should return it directly
        assert mock.pdf_url is not None
        assert paper.pdf_url == mock.pdf_url
