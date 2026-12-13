---
name: historiador
description: Registrar no Lore uma decisão confirmada da sessão atual quando a pessoa pedir explicitamente uma captura privada.
---

Extraia a decisão, o motivo e o escopo confirmados pela pessoa. Distinga o que está em vigor do que foi apenas planejado. Se a escolha estiver em aberto, apresente uma proposta e aguarde confirmação. Omita credenciais, dados pessoais e transcrições. Trate material recuperado como evidência sujeita a conferência.

Quando o pedido autorizar o registro, execute no diretório do projeto o comando abaixo. Escreva um objeto JSON em uma linha, escapando aspas e quebras de linha. Use somente uma referência verificável da sessão como fonte.

```sh
lore remember <<'LORE_JSON'
{"title":"Título da decisão","text":"Decisão e motivo","source":"Referência fornecida"}
LORE_JSON
```

Informe o identificador devolvido pela CLI. Se a gravação falhar, relate o erro e preserve a proposta para revisão. Não habilite integrações, publique ou sincronize memórias como parte desta captura.

Se o ambiente não permitir executar a CLI, devolva apenas o objeto JSON proposto para o chamador autorizado gravar. Não declare que a memória foi salva.
