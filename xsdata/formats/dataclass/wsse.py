from xsdata.formats.dataclass.models.generics import AnyElement

OASIS = "http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss"
WSSE = f"{OASIS}-wssecurity-secext-1.0.xsd"
PASSWORD_TEXT = f"{OASIS}-username-token-profile-1.0#PasswordText"


def username_token(username: str, password: str) -> AnyElement:
    """Create a WS-Security header with a username and a plain text password.

    Args:
        username: The username
        password: The password, only send it over https

    Returns:
        The security element, for a SOAP header that accepts any element.
    """
    return AnyElement(
        qname=f"{{{WSSE}}}Security",
        children=[
            AnyElement(
                qname=f"{{{WSSE}}}UsernameToken",
                children=[
                    AnyElement(qname=f"{{{WSSE}}}Username", text=username),
                    AnyElement(
                        qname=f"{{{WSSE}}}Password",
                        text=password,
                        attributes={"Type": PASSWORD_TEXT},
                    ),
                ],
            )
        ],
    )
