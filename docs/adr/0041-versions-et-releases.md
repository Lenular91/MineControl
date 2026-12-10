# 0041 – Versions et releases

- **Statut** : acceptée — 2026-12-10
- **Conception** : [dépôt et release](../superpowers/specs/2026-12-10-depot-et-release-design.md)

## Contexte

MineControl était resté en 0.1.0 depuis son début, et le seul installateur
fabriqué datait du 8 décembre : rien n'indiquait ce qu'un utilisateur
téléchargeait ni ce qui avait changé.

## Décision

- **Versionnage sémantique** `MAJEURE.MINEURE.CORRECTIF` : majeure quand les
  données ou l'API changent sans compatibilité, mineure pour une nouvelle
  fonction, correctif pour un bug.
- **Une seule source** : `version` de `backend/pyproject.toml`, lue par
  l'application (`/api/v1/health`) et par l'installateur
  (`MineControl-Setup-<version>.exe`). `frontend/package.json` porte le même
  numéro ; `tests/unit/test_version.py` l'impose.
- **Release** : la branche est fusionnée dans `main`, le tag annoté
  `vX.Y.Z` est posé sur le commit de fusion, puis une release GitHub publie
  l'installateur avec son SHA-256 et les notes de la version.
- **`CHANGELOG.md`** (Keep a Changelog) tenu à chaque version.
- **Badge « release »** des deux README : statique, mis à jour à chaque
  version. Le badge dynamique de shields.io ne lit pas un dépôt privé.
- Pas de mise à jour automatique (refusée) ni de signature de
  l'installateur (certificat payant) : Windows SmartScreen l'annonce, le
  README explique comment passer.

## Conséquences

- 1.0.0 est la première release publique, après 33 phases.
