from importlib import metadata


def load_entry_points(name: str) -> None:
    """Load the plugins for the given hook name."""
    for plugin in metadata.entry_points(group=name):
        plugin.load()
