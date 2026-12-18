# Configuración del repositorio en GitHub

Lo que no se puede guardar como fichero normal del repo (protecciones de rama y ajustes) se aplica una vez desde GitHub. Solo puede hacerlo una persona **admin** del repositorio (ahora mismo, @ManolitoAA).

Las protecciones están versionadas en [`.github/rulesets/`](../.github/rulesets/): si se cambian, se cambia el JSON por PR y se vuelve a aplicar.

## 0. Requisito: plan de GitHub

GitHub solo aplica rulesets en repositorios **privados** con GitHub Pro, Team o Enterprise. Con la cuenta gratuita, en un repo privado se pueden crear pero **no se aplican**. Opciones:

- Activar GitHub Pro gratis con el [GitHub Student Developer Pack](https://education.github.com/pack) en la cuenta propietaria (recomendado).
- Hacer el repositorio público.

## 1. Rama `develop`

Ya existe en el remoto. Si hubiera que recrearla: `git push origin main:develop`.

## 2. Ajustes de merge

Squash para entrar en `develop` y merge commit para promocionar a `main`; rebase desactivado. Las ramas se borran solas al mergear y el squash conserva la descripción de la PR, para que no se pierda el `Closes #N`:

```bash
gh api -X PATCH repos/ManolitoAA/Data_Project_Grupo5 \
  -F allow_squash_merge=true \
  -F allow_merge_commit=true \
  -F allow_rebase_merge=false \
  -F delete_branch_on_merge=true \
  -f squash_merge_commit_title=PR_TITLE \
  -f squash_merge_commit_message=PR_BODY
```

## 3. Rulesets

```bash
gh api -X POST repos/ManolitoAA/Data_Project_Grupo5/rulesets --input .github/rulesets/develop.json
gh api -X POST repos/ManolitoAA/Data_Project_Grupo5/rulesets --input .github/rulesets/main.json
```

También se pueden importar desde *Settings → Rules → Rulesets → New ruleset → Import a ruleset*.

| Regla | `develop` | `main` |
|---|:---:|:---:|
| No se puede borrar ni hacer force push | ✅ | ✅ |
| PR obligatoria | ✅ | ✅ |
| Aprobaciones mínimas | 1 | 2 |
| Aprobación de code owner | ✅ | ✅ |
| Se descartan aprobaciones si hay commits nuevos | ✅ | ✅ |
| El último push lo aprueba otra persona | ✅ | ✅ |
| Conversaciones resueltas | — | ✅ |
| Merge permitido | Squash | Merge commit |
| Checks del CI en verde y rama actualizada | ✅ | ✅ |
| Check «Rama origen de la promoción» (solo desde `develop`) | — | ✅ |

**Aprobación del profesor en `main`:** GitHub no permite exigir la aprobación de una persona concreta solo en una rama. Es una norma del equipo (ver `CONTRIBUTING.md`): no se mergea a `main` sin ella.

Para comprobar que se han aplicado:

```bash
gh api repos/ManolitoAA/Data_Project_Grupo5/rulesets --jq '.[] | {name, enforcement}'
```

## 4. Colaboradores

Añadir a **Sonia** (Profes Nómadas) y **Pedro** (EDEM) desde *Settings → Collaborators*.

## 5. Descripción del repo

Completar la descripción y el enlace a la documentación desde la rueda de *About* en la portada del repo.
