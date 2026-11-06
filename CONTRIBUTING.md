# Como trabalhar no repositório

O Sentinela usa uma branch fixa, a `main`, e uma branch curta para cada evolutiva. Cada evolutiva entra na `main` por um PR, e a branch é apagada sozinha depois do merge. Assim o repositório fica só com a `main` e o que está em andamento.

## Fluxo de uma evolutiva

```
main ──► feat/nome ──PR (testes passando)──► main
                                              │
                                   branch apagada sozinha
```

1. Crie a branch a partir da `main` atualizada:
   ```sh
   git switch main && git pull
   git switch -c feat/busca-por-autor
   ```
2. Faça os commits e envie: `git push -u origin feat/busca-por-autor`.
3. Abra o PR para a `main`. O GitHub roda o estilo (ruff), confere as migrações e roda os testes.
4. Com tudo verde, mescle com **Squash and merge** (um commit por evolutiva na `main`). A branch é apagada automaticamente.

Ninguém faz commit direto na `main`. Tudo entra por PR.

## Nome das branches

Formato: `tipo/descricao-curta`, em minúsculas, palavras separadas por hífen, sem acento.

| Tipo | Quando usar | Exemplo |
| --- | --- | --- |
| `feat/` | Funcionalidade nova | `feat/tema-escuro` |
| `fix/` | Correção de bug | `fix/filtro-de-periodo` |
| `refactor/` | Reorganização sem mudar o comportamento | `refactor/componentes-de-filtro` |
| `test/` | Só testes | `test/coleta-sem-internet` |
| `docs/` | Só documentação | `docs/guia-de-instalacao` |
| `chore/` | Configuração, dependências, automações | `chore/atualiza-django` |

Branches abertas pelo Claude seguem o padrão `claude/...` e também são aceitas.

O workflow `Conferir branch do PR` barra o PR quando o nome sai do padrão ou o destino não é a `main`.

## Limpeza automática de branches

- **Depois do merge:** o workflow `Apagar branch após merge` apaga a branch do PR.
- **Faxina semanal:** toda segunda o workflow `Limpar branches antigas` apaga o que sobrou: branches cujo PR foi mesclado e branches de PR fechado sem merge há mais de 30 dias. Branches sem PR não são apagadas, só listadas no resumo da execução. Dá para rodar na hora em Actions > Limpar branches antigas > Run workflow (marque "Só listar" para simular).
- A `main` nunca é apagada.

Os commits de uma branch apagada continuam no PR. Para recuperar, use o botão "Restore branch" no PR.

## Quando houver servidor de homologação

Se o Sentinela for publicado em um servidor, vale criar uma branch `homolog` para testar antes da produção, como no SouJô. Até lá, uma branch fixa basta.
