# Bug Hunting Report -- 2026-03-07 (pipeline-11)

> Run 3 post-corrections templates. Full scan, 7 hunters (6 CLI + 1 browser inline).

## Resume executif

- **Hunters** : 6/7 OK (owasp FAIL -- max_turns SDK fallback)
- **Raw findings** : 49
- **Apres dedup** : 28 nouveaux (F-143 a F-170) + 24 KNOWN + 1 resolved-dup
- **Skeptic** : FAIL (SDK fallback, 0 verdicts)
- **Referee** : OK (9 findings, 3 originaux)
- **Reconciliation** : OK (28 CONFIRMED, 0 REFUTED)
- **Browser** : OK inline (4 pages publiques, 0 findings)

## Findings par tier

### Action Required (HAUT) -- 4

| F-ID | Classe | Description |
|------|--------|-------------|
| F-143 | correctness | Usage tracking key mismatch email vs UUID -- dashboard admin toujours 0 |
| F-144 | correctness | check_satellite_visibility manque guard "error" SGP4 -- KeyError crash |
| F-155 | dep | rollup path traversal (GHSA-mw96-cpmx-2vgc) -- npm transitif |
| F-167 | correctness | Redis decr rollback non protege -- 500 si Redis down pendant quota check |

### Recommended (MOYEN) -- 10

| F-ID | Classe | Description |
|------|--------|-------------|
| F-145 | correctness | check_and_increment non atomique -- race condition quota |
| F-146 | correctness | Scheduler commit d'erreur masque exception originale |
| F-147 | correctness | scan_region POI loop IntegrityError sans rollback |
| F-156 | dep | DOMPurify XSS bypass (GHSA-v2wj-7wpq-c8vv) |
| F-157 | dep | pip CVE-2025-8869 symlink extraction |
| F-158 | dep | pip CVE-2026-1703 path traversal wheels |
| F-160 | frontend | eslint-disable exhaustive-deps Aladin |
| F-168 | owasp | Logout sans JTI blacklist refresh token |
| F-169 | owasp | GDPR purge email/UUID mismatch -- Art.17 violation |

### Minor (BAS/INFO) -- 14

| F-ID | Classe | Description |
|------|--------|-------------|
| F-148 | endpoint | GET /auth/export sans response_model |
| F-149..F-154 | endpoint | 6x GET launch_risk sans response_model |
| F-159 | frontend | console.debug en DEV guard (INFO) |
| F-161..F-165 | frontend | 5x index-as-key React |
| F-166 | frontend | import * dans test |
| F-170 | correctness | Acces cache._redis prive |

## KNOWN (existants, non re-numerotes)

| F-ID | Description |
|------|-------------|
| F-117 | ESLint CVE chain minimatch+ajv |
| F-023 | React 19 migration (bloque resium) |
| F-132 | 8+ updates mineures frontend |
| F-133 | Updates patch/minor backend |

## Resolved-Duplicate

| Tag | F-ID original | Note |
|-----|---------------|------|
| F-089 | Rollback decr | Fix potentiellement partiel ou regression. Rouvert comme F-167. |

## Agents v2

| Agent | Status | Turns | Findings |
|-------|--------|-------|----------|
| Skeptic | FAIL (SDK fallback Opus, 21 turns, no output) | 21 | 0 |
| Referee | OK | 39 | 9 (3 originaux) |
| Reconciliation | OK | 11 | 28 CONFIRMED |

## Metriques pipeline

| Metrique | Valeur |
|----------|--------|
| Hunters CLI dispatches | 6 |
| Hunters CLI OK | 5/6 |
| Browser inline | OK (4 pages) |
| Aggregator | OK |
| Skeptic | FAIL |
| Referee | OK |
| Reconciliation | OK |
| Cout estime total | ~$8-10 |
