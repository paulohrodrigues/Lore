# P02 — Instalação experimental

O grupo opcional de desenvolvimento `native` isola as bibliotecas da POC. A CLI padrão continua sem FAISS e ONNX. A inferência usa uma operação de negação com dois números e testa o resultado em um índice exato. A escolha do modelo e a comparação com Sentence Transformers ficam em P04.

| Ambiente | Instalação fria | Reinstalação offline | Resultado |
|---|---|---|---|
| Debian 12 x86_64 sem Python no PATH | 12 s | Menos de 1 s | CLI, FTS5, ONNX CPU e FAISS passaram nas duas execuções |
| Ubuntu x86_64 | 2 s | 1 s | CI aprovada |
| macOS 15 ARM64 | 4 s | Menos de 1 s | CI aprovada |
| Windows Server 2025 x64 | 10 s | 3 s | CI aprovada |

[Execução da matriz no GitHub](https://github.com/paulohrodrigues/Lore/actions/runs/48904128975). Os runners instalaram CPython 3.12.13 em um diretório temporário e validaram a origem do interpretador, CLI, FTS5, ONNX e FAISS nas duas execuções. Os downloads de Python, ONNX Runtime e FAISS em MiB foram 16,8 / 21,5 / 5,4 no macOS e 20,8 / 15,9 / 16,3 no Windows. Os tempos não incluem o provisionamento do uv. Apenas o contêiner Debian verificou a ausência de Python no PATH.

Amostra única com resolução de segundos. O uv 0.10.9 já estava disponível. Principais downloads informados pelo uv em MiB foram CPython 3.12.13 (32,3), FAISS CPU 1.16.1 (19,2), NumPy 2.5.5 (15), ONNX 1.23.2 (8,5) e ONNX Runtime 1.32.0 (26,5). SQLite 3.50.4 veio com Python. A reinstalação reutiliza o runtime e o cache de pacotes. O lockfile não traz wheel do ONNX Runtime 1.32.0 para macOS Intel com CPython 3.12. Essa arquitetura fica sem suporte confirmado.

## Reprodução

Com uv 0.10.9 e Bash, execute `bash scripts/install-check.sh` na raiz do projeto. O script usa uma pasta temporária para o Python gerenciado, o ambiente virtual e o cache. O job native usa o mesmo teste nos três sistemas. Os runners podem ter Python instalado. O teste exige que o interpretador venha do diretório temporário gerenciado pelo uv.

Para reproduzir o teste adicional sem Python no PATH, em Linux x86_64 com Docker e o binário uv local, execute

```bash
docker run --rm -v "$(command -v uv):/usr/local/bin/uv:ro" \
  -v "$PWD:/work:ro" -w /work node:22-bookworm-slim \
  bash -ec '! command -v python3 && ! command -v python && bash scripts/install-check.sh'
```

Docker é usado apenas para isolamento do teste. A execução local não comprova o provisionamento do próprio uv nem substitui os resultados dos outros sistemas.
