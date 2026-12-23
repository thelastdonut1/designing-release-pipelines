"""Who may have which files. It hands out links that last five minutes and keeps the list of customers."""
from tiny_bucket import signed_link

CUSTOMERS = {                                    # a customer's code -> what it opens
    "code-17": ["larkspur/2.4.1/", "larkspur/2.5.0-beta/"],
    "code-23": ["larkspur/2.4.1/"],
}


def front_desk(code, name):
    if not any(name.startswith(prefix) for prefix in CUSTOMERS.get(code, [])):
        return 403, None
    return 302, signed_link("helpdesk", "GET", name, seconds=300)
