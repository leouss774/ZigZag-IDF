# Contribution

## Workflow Git

1. Créer une branche depuis la branche principale.
2. Garder les changements ciblés et ajouter des tests pour tout nouveau comportement.
3. Exécuter `make test` et `make lint` avant d'ouvrir une pull request.
4. Décrire le changement, les validations effectuées et les éventuelles migrations dans la pull request.

## Conventions

- Python : annotations de types, formatage Black et lint Ruff.
- Les contrats sous `shared/` doivent être coordonnés par les équipes concernées.
- Les prompts versionnés se trouvent dans `agents/prompts/`.
- Ne jamais committer de secrets, de données personnelles ou de données de test réelles.
- Les changements de conception significatifs sont documentés dans `docs/adr/`.
