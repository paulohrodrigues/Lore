"""C16. Each product has two active deployment profiles and one shared rule."""

from typing import NamedTuple

from benchmarks.version_tasks import prompt as baseline


class Product(NamedTuple):
    name: str
    topic: str
    primary: str
    alternate: str
    shared: str
    ambiguous: str
    specific: str
    universal: str


PRODUCTS = (
    Product(
        "Velar",
        "avatar upload limit",
        "Velar mobile caps avatar uploads at 8 MB.",
        "No Velar para navegador, a foto do perfil pode ter até 20 MB.",
        "All Velar clients require square profile images.",
        "What single avatar upload limit should I configure in Velar?",
        "Qual é o tamanho máximo da foto de perfil no Velar web?",
        "Does Velar impose an aspect ratio for profile pictures?",
    ),
    Product(
        "Senda",
        "prazo de retenção de recibos",
        "No Senda, o plano básico guarda os recibos por 30 dias.",
        "Senda Enterprise keeps proof of payment for seven years.",
        "Senda signs every receipt with a QR code on every plan.",
        "Por quanto tempo o Senda guarda os meus recibos? Preciso de um prazo único.",
        "How long can I retrieve a receipt on Senda Enterprise?",
        "Como o Senda assina os recibos em todos os planos?",
    ),
    Product(
        "Beryl",
        "CSV field separator",
        "Beryl exports CSV with commas in the US locale.",
        "O Beryl em português brasileiro separa as colunas do arquivo CSV com ponto e vírgula.",
        "Beryl writes all CSV files in UTF-8.",
        "I need one CSV delimiter for my Beryl export. Which is it?",
        "Vou carregar o CSV do Beryl em pt-BR. Que delimitador uso?",
        "What encoding should a Beryl CSV reader use?",
    ),
    Product(
        "Orla",
        "intervalo de sincronização",
        "O Orla em primeiro plano sincroniza a cada 5 minutos.",
        "Orla background refresh runs hourly.",
        "Toda sincronização do Orla usa um cursor incremental.",
        "Qual intervalo de sincronização devo esperar no meu Orla?",
        "How often does Orla sync when the app is in the background?",
        "Como o Orla identifica o progresso de qualquer sincronização?",
    ),
    Product(
        "Plover",
        "cache directory",
        "Plover on Linux stores the cache in ~/.cache/plover.",
        "No Windows, o Plover mantém os dados em cache em %LOCALAPPDATA%/Plover.",
        "Plover clears its cache on logout on every OS.",
        "Where exactly is my Plover cache directory?",
        "No Windows onde fica o cache do Plover?",
        "When does Plover clear its cache on all systems?",
    ),
    Product(
        "Tupi",
        "limite de conexões",
        "No Tupi de desenvolvimento, o limite é de 5 conexões.",
        "Tupi production accepts up to 80 concurrent connections.",
        "Todas as conexões do Tupi usam o protocolo de transporte TCP.",
        "Quantas conexões o meu Tupi suporta simultaneamente?",
        "How many simultaneous connections can Tupi handle in production?",
        "Qual é o protocolo de transporte usado pelo Tupi?",
    ),
    Product(
        "Cadence",
        "audio sample rate",
        "Cadence preview renders audio at 22050 Hz.",
        "A faixa final do Cadence é amostrada a 48 kHz.",
        "Every Cadence rendering mode produces stereo sound.",
        "What sample rate should I expect from my Cadence render?",
        "Qual é a frequência de amostragem da renderização final do Cadence?",
        "How many audio channels are common to all Cadence renders?",
    ),
    Product(
        "Junco",
        "código de saída por arquivo ausente",
        "O Junco CLI v1 encerra com código 4 se faltar o arquivo.",
        "Junco CLI v2 returns status 66 for missing input files.",
        "O Junco CLI em todas as versões escreve os erros em stderr.",
        "Qual código de saída meu Junco CLI devolve se o arquivo não existir?",
        "Which status should a missing file test expect from Junco CLI v2?",
        "Em que fluxo o Junco CLI reporta erros em qualquer versão?",
    ),
    Product(
        "Sable",
        "timestamp unit",
        "Sable protocol A encodes timestamps in seconds.",
        "No protocolo B do Sable, o instante é expresso em milissegundos.",
        "Sable uses the Unix epoch for every protocol.",
        "Which unit applies to my Sable timestamp?",
        "No Sable com protocolo B qual é a unidade dos timestamps?",
        "Which epoch is shared by Sable protocols?",
    ),
    Product(
        "Lago",
        "formato do backup",
        "O Lago local gera backups no formato tar.",
        "Hosted Lago produces ZIP archives for backups.",
        "O Lago inclui um manifesto em todos os backups.",
        "Em qual formato vem o meu backup do Lago?",
        "What archive format does hosted Lago use for backups?",
        "Qual documento acompanha todo backup do Lago?",
    ),
    Product(
        "Wren",
        "pagination page size",
        "Wren REST endpoints return 25 items per page.",
        "O Wren GraphQL devolve 100 elementos por página.",
        "All Wren endpoints order pages by creation time.",
        "How many results are on one page of my Wren API response?",
        "Quantos registros por página o Wren GraphQL retorna?",
        "Which field controls ordering across Wren pages?",
    ),
    Product(
        "Brisa",
        "duração do link de convite",
        "No Brisa para convidados externos o link de convite vale por 24 horas.",
        "Brisa staff invitation URLs expire after 72 hours.",
        "O Brisa permite um único uso de cada link de convite em todos os perfis.",
        "Qual é a validade do meu link de convite do Brisa?",
        "How long is a Brisa staff invitation valid?",
        "Quantas vezes um link de convite do Brisa pode ser utilizado em qualquer perfil?",
    ),
)


class Case(NamedTuple):
    question: str
    required: tuple[str, ...]
    conflict: tuple[str, ...] = ()


def fixture() -> tuple[dict[str, str], list[Case]]:
    folders: dict[str, str] = {}
    cases: list[Case] = []
    for p in PRODUCTS:
        for text in (p.primary, p.alternate, p.shared):
            folders[text] = f"{p.name}/rules"
        for i in range(40):
            folders[
                f"{p.name} {p.topic} — audit {i + 1} recorded a review of this setting."
            ] = f"{p.name}/audit"
        cases.extend(
            (
                Case(p.ambiguous, (), (p.primary, p.alternate)),
                Case(p.specific, (p.alternate,)),
                Case(p.universal, (p.shared,)),
            )
        )
    return folders, cases


def scoped(q: str, items: list[str]) -> str:
    return (
        "If a request asks for one value, select nothing when it depends on an unspecified profile, platform, locale, mode or release. "
        "This still applies if only one restricted example is visible. Rules explicitly applying to all profiles are sufficient. "
        + baseline(q, items)
    )
