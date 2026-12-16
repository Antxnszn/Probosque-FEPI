import httpx


def readonly_client(base_url):
    """Cliente para lecturas; pruebas futuras de escritura requieren entorno aislado."""
    return httpx.Client(base_url=base_url, timeout=10.0, follow_redirects=False)
