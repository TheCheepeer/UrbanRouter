import httpx


class HTTPClientManager:
    """
    Singleton que gerencia uma instância compartilhada do httpx.AsyncClient.
    Motivo: Reutilizar conexões TCP (Keep-Alive) entre o Gateway e os microsserviços internos.
    """

    client: httpx.AsyncClient = None

    @classmethod
    def get_client(cls) -> httpx.AsyncClient:
        if cls.client is None:
            # Configuração de Resiliência e Performance
            cls.client = httpx.AsyncClient(
                timeout=5.0,  # Se o fleet-service demorar +5s, corta (Fail Fast)
                limits=httpx.Limits(
                    max_keepalive_connections=20,  # Mantém 20 tubos abertos
                    max_connections=100,  # Limite total
                ),
            )
        return cls.client

    @classmethod
    async def close_client(cls):
        """Limpeza graciosa ao desligar o container"""
        if cls.client:
            await cls.client.aclose()
            cls.client = None
