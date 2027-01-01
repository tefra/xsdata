import io
from typing import Any

from lxml import etree

from xsdata.codegen import opener
from xsdata.exceptions import ParserError
from xsdata.logger import logger


class DtdResolver(etree.Resolver):
    """Load a remote dtd, along with all the files it includes.

    Only http(s) resources are loaded, a dtd can send the content of
    a local file to a remote host.

    Args:
        location: The dtd location uri
        source: The dtd content

    Attributes:
        files: A uri/content map of the loaded files
    """

    def __init__(self, location: str, source: bytes):
        """Initialize the resolver."""
        self.location = location
        self.files = {location: source}

    def load(self) -> Any:
        """Load the included files and return the lxml dtd instance."""
        # Without recover, mistakes that a local dtd gets away with are fatal.
        # The external entities are safe, the resolver only loads http(s) files.
        parser = etree.XMLParser(  # NOSONAR
            load_dtd=True, resolve_entities=True, recover=True
        )
        parser.resolvers.add(self)
        document = f'<!DOCTYPE root SYSTEM "{self.location}"><root/>'
        tree = etree.parse(io.BytesIO(document.encode()), parser)
        for entry in parser.error_log:
            if entry.level == etree.ErrorLevels.FATAL:
                raise ParserError(f"Invalid dtd: {entry}")

            logger.warning(entry.message)

        return tree.docinfo.externalDTD

    def resolve(self, system_url: str, public_id: str, context: Any) -> Any:
        """Return the content of the file, or a comment if it's missing or empty."""
        if system_url not in self.files:
            self.fetch(system_url)

        # libxml2 2.15 fails for empty files in conditional sections
        content = self.files.get(system_url) or b"<!-- -->"
        return self.resolve_string(content, context, base_url=system_url)

    def fetch(self, uri: str) -> None:
        """Fetch the included file."""
        if not uri.startswith(("http://", "https://")):
            logger.warning("Skipping non http resource %s", uri)
            return

        try:
            logger.info("Fetching %s", uri)
            self.files[uri] = opener.open(uri).read()  # nosec
        except OSError:
            logger.warning("Resource not found %s", uri)
