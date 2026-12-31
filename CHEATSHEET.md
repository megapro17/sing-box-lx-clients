# sing-box-lx-clients — шпаргалка

Все команды выполнять из корня репозитория (или с `-R megapro17/sing-box-lx-clients`).

## Локальные проверки

```bash
python3 -m compileall -q scripts
python3 -m unittest discover -s scripts/tests -v
bash -n scripts/publish_release.sh
```

## Сборка вручную (workflow_dispatch)

```bash
# свежий upstream-релиз (авто-выбор 1.15 rc / 1.14 stable)
gh workflow run build-clients.yml -R megapro17/sing-box-lx-clients --ref master

# конкретный тег lx; overwrite_release=true перезаливает существующий релиз без -r2
gh workflow run build-clients.yml -R megapro17/sing-box-lx-clients --ref master \
  -f lx_tag=v1.15.0-lx.1-rc.18 -f overwrite_release=true
gh workflow run build-clients.yml -R megapro17/sing-box-lx-clients --ref master \
  -f lx_tag=v1.14.12-lx.65 -f overwrite_release=true
```

## Статус, логи, релизы

```bash
gh run list -R megapro17/sing-box-lx-clients --limit 10
gh run view <run-id> -R megapro17/sing-box-lx-clients --log-failed
gh release list -R megapro17/sing-box-lx-clients --limit 20
gh release view <tag> -R megapro17/sing-box-lx-clients --json assets --jq '.assets[].name'
gh api repos/Leadaxe/sing-box-lx/releases?per_page=5 --jq '.[] | [.tag_name,.prerelease,.published_at] | @tsv'
```

Удалить лишний релиз вместе с тегом:

```bash
gh release delete <tag> -R megapro17/sing-box-lx-clients --yes --cleanup-tag
```

## Патчеры вручную

```bash
python3 scripts/patch_libbox.py /path/to/sing-box-lx
python3 scripts/patch_boxdd_tags.py /path/to/sing-box-lx --update-repo megapro17/sing-box-lx-clients
python3 scripts/patch_sfa.py /path/to/sing-box-for-android \
  --app-id io.nekohasekai.sfa.lx --app-name sing-box-lx \
  --lx-version 1.14.12-lx.65 --rev 1 \
  --update-repo megapro17/sing-box-lx-clients \
  --write-metadata dist/SFA-version-metadata.json --skip-groups-patch
python3 scripts/generate_release_notes.py --lx-tag v1.14.12-lx.65 --output release-notes.md
```

## Автопочинка (webhook на роутере `aurora-router`)

```bash
ssh router 'systemctl --user status sing-box-autofix-webhook sing-box-autofix-worker --no-pager'
ssh router 'journalctl --user -u sing-box-autofix-webhook -u sing-box-autofix-worker -n 100 --no-pager'
ssh router 'ls -la ~/.local/state/sing-box-autofix/{queue,done,failed,runs}'
ssh router 'curl -fsS http://127.0.0.1:8091/health'
```

Скрипты и конфиг: `~/.local/share/sing-box-autofix/{webhook.py,worker.py}`, `~/.config/sing-box-autofix/config.json`, секрет — `~/.config/sing-box-autofix/webhook-secret` (не выводить в чат/логи).
