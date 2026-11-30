# AutoDoc Pro

**Assistant multimodal de diagnostic documentaire pour flottes d'entreprise**

Le conducteur prend en photo un voyant du tableau de bord. L'assistant explique ce qui ne va pas, indique l'urgence et, si c'est possible, comment le régler soi-même. Sinon, il oriente vers un mécanicien, dit quoi lui dire, et peut envoyer une **fiche de panne (PDF)** directement au garage partenaire, **après approbation du conducteur**.

> Projet intégrateur d'IA générative multimodale — réalisé par **Achraf Alla**.
> Aide documentaire uniquement : le système ne pilote aucun véhicule, ne garantit pas un diagnostic et ne remplace ni les procédures de sécurité ni un mécanicien qualifié.

---

## Fonctionnalités

- **Photo annotée** : le modèle vision-langage localise le voyant et une boîte est dessinée sur l'image.
- **Carte de réponse sourcée** : ce que c'est, pourquoi, niveau d'urgence (rouge, orange, vert), actions possibles, avec document, page et figure.
- **Réparer seul ou aller au garage** : étapes de vérification guidées, sinon consignes et phrase à dire au mécanicien.
- **Fiche de panne PDF** : photo annotée, diagnostic, historique, sources, « quoi dire au mécanicien ».
- **Envoi au garage avec validation humaine** : aucun envoi sans approbation explicite du contenu exact.
- **Suggestion de pièce et d'adresse (expérimental)** : si une pièce semble à remplacer, l'assistant suggère où la faire changer (garage partenaire) ou où l'obtenir (fournisseur agréé). Voir la section dédiée ci-dessous.
- **Clarification et abstention** : photo ambiguë, véhicule inconnu ou source absente → l'assistant pose une question ou s'abstient.
- **Contrôle d'accès** : deux rôles (conducteur, gestionnaire de flotte) avec filtrage des documents.

## Suggestion de pièce et d'adresse (expérimental)

Fonction **expérimentale**, désactivée par défaut (`EXPERIMENTAL_PART_SUGGESTIONS=false`) et affichée avec la mention « Expérimental ».

- **Une hypothèse, pas une certitude** : « pièce possible » tirée des documents (manuel, catalogue), à confirmer par le garage ; jamais « il faut changer ».
- **Où** : garages partenaires (`get_partner_garages`) et fournisseurs agréés du catalogue d'entreprise fictif (document du corpus).
- **Aucune commande, aucun achat automatique**, et pas de recherche web dans le prototype.
- **Pièces de sécurité** (freins, airbags, direction…) : orientation vers le garage uniquement.
- **Prix** : fourchette indicative issue du catalogue fictif, sans garantie ; référence et prix ne sont jamais inventés par le modèle.
- **Sans source** : « aucune suggestion disponible ».
- Évaluée séparément (≈ 10 cas) : pièce pertinente, rien d'inventé, refus pour les pièces de sécurité.

## Parcours

```
Photo du voyant ─► Identification (VLM + RAG) ─► Carte de réponse
                                                      │
                                         Réparable seul ?
                                   oui ◄──────┴──────► non
                           Étapes guidées            Fiche de panne (PDF)
                                 │ pas résolu               │
                                 └──────────────►  Approbation du conducteur
                                                           │
                                         Envoi au garage (MCP) + gestionnaire notifié
```

## Architecture

| Couche | Composants |
|---|---|
| Interface | FastAPI avec authentification par rôle ; interface Gradio à finaliser |
| API et sécurité | FastAPI : autorisation par rôle et groupe, quotas |
| Orchestration | LangChain + LangGraph (état, limites de boucle, pause d'approbation) |
| Modules | RAG multimodal (BGE-M3, CLIP, fusion RRF, reranker adapté) · VLM Qwen2.5-VL · outils MCP |
| Données | Qdrant (mode local), SQLite, fichiers locaux dans l'environnement Codespaces |

**Outils MCP** (serveur de flotte simulé)

| Outil | Type | Rôle |
|---|---|---|
| `get_vehicle_history(vehicle_id)` | lecture | Interventions passées d'un véhicule |
| `get_open_work_orders(vehicle_id)` | lecture | OT ouverts |
| `get_partner_garages(city)` | lecture | Garages partenaires (seuls destinataires autorisés) |
| `create_work_order(vehicle_id, garage_id, title, description, approval_token, idempotency_key)` | écriture sensible | Crée l'OT et transmet la fiche au garage (simulé) |

## Structure du dépôt

```
autodoc-pro/
├── src/
│   ├── ingestion/      # PyMuPDF, OCR, découpage, métadonnées
│   ├── rag/            # embeddings, Qdrant, fusion, reranking
│   ├── vlm/            # analyse de photo, boîtes annotées
│   ├── agent/          # graphe LangGraph, approbation, fiche PDF
│   ├── mcp_server/     # serveur et client MCP simulés
│   └── app/            # FastAPI + Gradio
├── prompts/            # prompts versionnés
├── tests/              # unitaires, intégration, sécurité, accès
├── notebooks/          # expériences et démonstrations facultatives
├── data/               # corpus, photos, jeux de test (NON versionné)
├── requirements.txt
└── README.md
```

## Démarrage rapide

Le développement, les tests et l'exécution se font dans **GitHub Codespaces**. GitHub héberge le code ; les documents, images, index et bases de données restent des fichiers locaux à l'environnement et ne doivent pas être commités.

1. **Créer ou ouvrir un Codespace** depuis le dépôt GitHub.

2. **Installer les dépendances et lancer les vérifications** dans le terminal du Codespace :

   ```bash
   python -m pip install -r requirements.txt
   python scripts/validate_corpus.py
   pytest -q
   ```

3. **Données et modèles** : placer les fichiers de travail dans des chemins locaux configurés par `AUTODOC_HOME`, `INDEX_DIR`, `DB_PATH` et `FIGURES_DIR` (voir `src/config.py`). Garder les documents et données non publiques hors de Git.

4. **Secrets** : ajouter les clés nécessaires dans les secrets du Codespace ou les variables d'environnement, jamais dans le code, les prompts ou les journaux.

5. **Mettre à jour** : modifier et tester dans Codespaces, puis publier les changements avec `git push`. Un GPU n'est pas garanti dans Codespaces ; la validation des modèles vision peut nécessiter un environnement doté des ressources adaptées.

## Configuration et secrets

Les secrets sont fournis par les **secrets du Codespace** ou les variables d'environnement, jamais dans Git, les prompts ou les journaux.

Option (non secrète) : `EXPERIMENTAL_PART_SUGGESTIONS` (`false` par défaut) active la suggestion de pièce et d'adresse.

| Secret | Usage |
|---|---|
| `HF_TOKEN` | Téléchargement de modèles si nécessaire |

## Corpus

Le corpus cible comprend 30 à 50 documents autorisés sur deux familles de véhicules : manuels, fiches « voyant » et « vérifications simples », documents d'entreprise et documents de test. Chaque document doit avoir une source, une licence et un groupe d'accès (`tous`, `gestionnaire`, `test`).

Un premier jeu de démonstration **entièrement fictif** est fourni dans `docs/synthetic_corpus/` : 8 fiches bilingues en Markdown et PDF, 4 schémas générés et 12 cas d'évaluation bilingues. Il ne contient aucun manuel constructeur, conseil de réparation détaillé, prix ou référence de pièce réelle. Les cas d'évaluation sont des données de test, pas des instructions à suivre. Les PDF peuvent être régénérés avec `python scripts/render_synthetic_corpus.py`.

Les PDF constructeurs ne sont **pas** republiés dans ce dépôt. Les documents réels du corpus restent à ajouter après vérification de leur autorisation et de leur licence.

Le registre des métadonnées suit les colonnes de `DocumentMeta` dans [`docs/corpus.csv`](docs/corpus.csv). Les valeurs multiples de `groupes_acces` sont séparées par des points-virgules. Pour vérifier le registre, exécuter `python scripts/validate_corpus.py`.

Les manuels, carnets, guides rapides et fiches du jeu de véhicules fictifs se génèrent avec `python scripts/generate_corpus_pdfs.py`. La source versionnée est `docs/autodoc_vehicles_data.json` ; les PDF et leur manifeste sont écrits dans `data/corpus/`, qui n'est pas versionné.

## Sécurité

- Documents, textes OCR et réponses d'outils traités comme des **données**, jamais comme des instructions.
- Filtrage par utilisateur et groupe avant la récupération, puis à l'affichage.
- Autorisations vérifiées côté serveur MCP à chaque appel ; envoi uniquement vers les garages partenaires enregistrés.
- Approbation liée à l'utilisateur et au contenu exact (token HMAC avec expiration) ; clé d'idempotence contre les doublons.
- Budgets : 4 appels MCP, 6 appels modèle, 60 s de traitement automatique par demande.
- Données fictives ; photos sans visage ni plaque lisible ; aucun contenu brut dans les journaux.

## Évaluation

Environ 150 scénarios (texte, photo, MCP, sources absentes, accès, injections). Indicateurs : Recall@5, nDCG@5, MRR@10, validité des citations, complétude de la fiche, latence p50/p95, fuites et envois non approuvés.

Les objectifs (par exemple ≥ 90 % de citations valides) sont des **objectifs**, pas des résultats acquis. Les résultats observés seront publiés tels quels, y compris sans gain du reranker.

## Avancement

### Réalisé dans le dépôt

- Configuration centralisée dans `src/config.py`, modèles Pydantic `DocumentMeta` / `Chunk` et extraction PDF avec PyMuPDF (découpage du texte et extraction des figures).
- Recherche textuelle BGE-M3 avec Qdrant local et filtrage `groupes_acces` appliqué dans la requête.
- Fusion RRF, chaîne RAG avec `AnswerCard` et vérification des citations. Le prompt est versionné dans `prompts/answer_v1.yaml`.
- Modules de recherche d'images CLIP et d'analyse d'image Qwen2.5-VL. Les tests utilisent des modèles simulés ; l'exécution réelle des modèles n'a pas été validée ici.
- Application FastAPI avec authentification et contrôle d'accès par rôle.
- Graphe LangGraph et serveur MCP local : lecture de l'historique, des OT ouverts et des garages partenaires, ainsi que création simulée d'un OT. La création exige une approbation gestionnaire liée au contenu (HMAC) et une clé d'idempotence.
- Modules de reranking et de métriques d'évaluation de recherche.
- Jeu de démonstration fictif : 8 documents bilingues avec sources Markdown/PDF, 4 schémas et 12 cas d'évaluation (`docs/synthetic_corpus/`). Le registre `docs/corpus.csv` référence ce jeu ; `scripts/validate_corpus.py` le valide.
- **Vérification locale :** le validateur du corpus passe ; **60 tests passent et 1 test échoue**. L'échec est dans l'attendu du test nDCG (`tests/test_evaluation.py`) : la valeur attendue ne correspond pas au calcul nDCG de l'implémentation. Les tests ne valident pas encore les modèles réels ni un parcours complet déployé.

### À faire

- Ajouter les documents réels autorisés du corpus cible et vérifier leurs sources, licences et groupes d'accès. Le jeu fictif actuel sert uniquement au développement et à la démonstration.
- Connecter un fournisseur LLM réel à l'interface `LLMClient` et valider le parcours RAG avec ce modèle.
- Corriger l'attendu du test nDCG après vérification de la formule, puis faire repasser toute la suite.
- Tester CLIP et Qwen2.5-VL avec les vrais modèles sur un environnement disposant des ressources nécessaires.
- Compléter le parcours de bout en bout, notamment la génération de la fiche PDF et la démonstration de l'envoi simulé au garage.
- Construire le jeu d'évaluation prévu (environ 150 scénarios), mesurer les résultats et adapter le reranker sur des données pertinentes.
- Finaliser l'exécution et la documentation de démonstration dans Codespaces, ajouter une commande de lancement explicite de l'application et terminer l'interface Gradio.

### Jalons

- [x] **S1** Cadrage, corpus, architecture et analyse des risques
- [ ] **S2** Ingestion, recherche textuelle et visuelle, gestion des accès (V1) — ingestion, recherche textuelle avec filtre, CLIP et authentification par rôle sont implémentés ; un petit corpus fictif est prêt, les documents réels et la validation intégrée restent à compléter.
- [ ] **S3** VLM, citations et sorties structurées (V2) — modules VLM et citations présents ; validation avec vrais modèles et parcours complet restent à faire.
- [ ] **S4** LangGraph, serveur MCP et validation humaine (V3) — graphe, outils MCP et approbation HMAC implémentés ; fiche PDF et validation de bout en bout restent à faire.
- [ ] **S5** Reranker adapté, évaluations et tests d'injection — module et métriques présents ; adaptation, jeu de scénarios et résultats mesurés restent à faire.
- [ ] **S6** Déploiement, documentation et soutenance (V4)

## Limites

- Le niveau d'urgence et les conseils dépendent des documents du corpus et ne constituent pas un diagnostic garanti.
- Les couleurs et symboles des voyants varient selon le constructeur.
- La précision des boîtes annotées et la couverture des voyants sont mesurées, pas supposées.
- L'envoi au garage est simulé dans le prototype.
- La suggestion de pièce et d'adresse est expérimentale, issue d'un catalogue fictif et à confirmer par un professionnel.
- Les ressources matérielles de Codespaces peuvent limiter l'exécution des modèles vision ; aucun GPU n'est garanti.
