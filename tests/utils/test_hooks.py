from unittest import TestCase, mock

from xsdata.utils.hooks import load_entry_points


class HooksTests(TestCase):
    @mock.patch("xsdata.utils.hooks.metadata.entry_points")
    def test_load_entry_points(self, mock_entry_points) -> None:
        first_ep = mock.Mock()
        second_ep = mock.Mock()
        mock_entry_points.return_value = [first_ep, second_ep]

        load_entry_points("foo")
        first_ep.load.assert_called_once_with()
        second_ep.load.assert_called_once_with()
        mock_entry_points.assert_called_once_with(group="foo")
