"""Deterministic, bilingual operational notes with no answers to multi.jsonl."""

from hashlib import sha256
from itertools import product

from benchmarks.fts5 import Document

TOPICS = (
    ("cache do catálogo", "catalog cache"),
    ("imagens de produtos", "product images"),
    ("relatório de estoque", "inventory report"),
    ("relatório de vendas", "sales report"),
    ("fila de pedidos", "order queue"),
    ("fila de webhooks", "webhook queue"),
    ("fila de devoluções", "returns queue"),
    ("checkout", "checkout"),
    ("reserva de estoque", "stock reservation"),
    ("reembolso por Pix", "Pix refund"),
    ("importação de preços", "price import"),
    ("etiquetas de entrega", "shipment labels"),
    ("análise manual de fraude", "manual fraud review"),
    ("carrinho anônimo", "anonymous cart"),
    ("comprovantes de pagamento", "payment receipts"),
    ("cupom de primeira compra", "first purchase coupon"),
)
SCOPES = (
    ("painel interno", "internal dashboard"),
    ("aplicativo móvel", "mobile app"),
    ("monitoramento", "monitoring"),
    ("portal de parceiros", "partner portal"),
)
NOTES = (
    (
        "A equipe de suporte recebe alertas de falha.",
        "Support receives failure alerts.",
    ),
    (
        "O gráfico de latência mostra o percentil 95.",
        "The latency chart shows the 95th percentile.",
    ),
    ("As métricas são agrupadas por região.", "Metrics are grouped by region."),
    (
        "O acesso ao histórico exige autenticação.",
        "History access requires authentication.",
    ),
    (
        "Os testes de integração usam dados fictícios.",
        "Integration tests use mock data.",
    ),
    (
        "O roteiro de diagnóstico inclui uma captura de tela.",
        "The troubleshooting guide includes a screenshot.",
    ),
    (
        "O indicador de saúde é atualizado a cada minuto.",
        "The health indicator refreshes every minute.",
    ),
    (
        "A documentação está disponível em dois idiomas.",
        "Documentation is available in two languages.",
    ),
    ("O link de ajuda abre uma nova aba.", "The help link opens a new tab."),
    (
        "As notificações de manutenção chegam por email.",
        "Maintenance notices arrive by email.",
    ),
    ("Os erros de rede aparecem em vermelho.", "Network errors appear in red."),
    (
        "A página de detalhes tem navegação por teclado.",
        "The details page supports keyboard navigation.",
    ),
    (
        "O ambiente de testes usa um domínio separado.",
        "The test environment uses a separate domain.",
    ),
    (
        "Os eventos de depuração incluem um identificador de rastreamento.",
        "Debug events include a trace identifier.",
    ),
    (
        "O histórico de incidentes permite filtrar por data.",
        "Incident history can be filtered by date.",
    ),
    (
        "O menu de configuração inclui um atalho de acessibilidade.",
        "The settings menu includes an accessibility shortcut.",
    ),
)


def distractors() -> list[Document]:
    texts = [
        f"{topic[i]} ({scope[i]}). {note[i]}"
        for topic, scope, note, i in product(TOPICS, SCOPES, NOTES, range(2))
    ]
    texts.sort(key=lambda text: sha256(text.encode()).digest())
    return [
        Document(id=f"noise-{i}", text=text, project="loja", status="active")
        for i, text in enumerate(texts)
    ]
