from unittest import TestCase

from xsdata.utils.graphs import strongly_connected_components


class GraphsTests(TestCase):
    def test_strongly_connected_components(self) -> None:
        edges = {
            "a": ["b", "c"],
            "b": [],
            "c": ["b", "d"],
            "d": ["c"],
        }

        result = sorted(sorted(scc) for scc in strongly_connected_components(edges))
        self.assertEqual([["a"], ["b"], ["c", "d"]], result)
