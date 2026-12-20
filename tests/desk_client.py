from time import monotonic, sleep


def lookup_page(client, *, data):
    """Follow the batch redirect and wait for mocked transports to finish."""
    response = client.post("/lookup", data=data)
    if response.status_code != 303:
        return response
    deadline = monotonic() + 3
    while monotonic() < deadline:
        page = client.get(response.location)
        if 'data-finished="yes"' in page.text:
            return page
        sleep(.01)
    raise AssertionError("Mocked batch did not complete")
