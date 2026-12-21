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
| Interface | Application web responsive HTML/CSS/JavaScript servie par FastAPI |
| API et sécurité | FastAPI : autorisation par rôle et groupe, quotas |
| Orchestration | LangChain + LangGraph (état, limites de boucle, pause d'approbation) |
| Modules | RAG multimodal (BGE-M3, CLIP, fusion RRF, reranker) · VLM Gemini via Google GenAI SDK (Qwen local facultatif) · outils MCP |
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
│   └── app/            # API FastAPI et interface web locale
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

3. **Configurer l'application** : les comptes membres peuvent s'inscrire depuis l'écran de connexion ; les inscriptions reçoivent uniquement le groupe `tous` et ne peuvent pas obtenir le rôle gestionnaire. Les comptes gestionnaires doivent être provisionnés par un administrateur de confiance via `AuthStore`. Le script de démarrage demande la clé Gemini dans le terminal (saisie masquée) à chaque lancement et la conserve uniquement dans le processus de l'application ; elle n'est pas enregistrée. Le script génère aussi `APP_SECRET_KEY` et `APPROVAL_HMAC_SECRET` en mémoire s'ils ne sont pas déjà définis. Le modèle par défaut est `gemini-3.5-flash-lite`, qui prend en charge les images et est gratuit sur le palier Free selon la tarification Gemini API. Ce palier a des quotas et une disponibilité limités. `VLM_MODEL` permet de remplacer le modèle.

   Pour tester **uniquement la description d'image Gemini** depuis le terminal, créer `data/figures/` et y placer des images JPEG, PNG ou WebP de voyants (ces données locales ne sont pas suivies par Git). Puis exécuter :

   ```bash
   python -m scripts.check_vlm
   ```

   Le script affiche les images sélectionnées, demande confirmation avant tout envoi, puis demande la clé Gemini sans l'afficher si `GEMINI_API_KEY` n'est pas déjà défini. Dans ce cas, il la place uniquement dans l'environnement de son propre processus et la retire avant de quitter ; si la variable était déjà définie, il la laisse inchangée. La clé n'est jamais écrite dans le code, un fichier ou l'historique du terminal. Pour quitter sans transmettre d'image, répondre `n` ; pour supprimer ensuite les images de test, effacer uniquement les fichiers concernés dans `data/figures/`. Toute image confirmée est transmise à Google Gemini : utiliser uniquement des images autorisées et sans données personnelles identifiantes. `FIGURES_DIR` peut pointer vers un autre dossier local.

   Pour indexer le corpus CSV et les PDF locaux dans Qdrant (la confirmation est demandée car l'index local existant sera remplacé), exécuter :

   ```bash
   python -m scripts.index_corpus
   ```

   Pour tester ensuite le **parcours complet Gemini + RAG** sans lancer FastAPI, placer une image dans `data/figures/`, puis lancer :

   ```bash
   python -m scripts.check_pipeline data/figures/dashboard.jpg \
     --question "Que signifie ce voyant et que recommande la documentation ?"
   ```

   Le script demande confirmation, puis une clé Gemini masquée si `GEMINI_API_KEY` n'est pas déjà définie. Il imprime la description visuelle et la `AnswerCard` sourcée. Par défaut, la recherche utilise le groupe `tous` ; `--groups` accepte les groupes d'accès du test (ce CLI local ne fait pas d'authentification, donc ne sélectionnez que les groupes autorisés pour votre test). L'image et les passages autorisés récupérés sont envoyés à Google Gemini, pas les PDF complets. Utiliser uniquement des images et documents autorisés.

   Pour lancer l'application, exécuter `scripts/simple_ui.py` depuis VS Code avec **Run Python File**, puis saisir la clé Gemini masquée dans le terminal. Il faut la saisir à nouveau après chaque arrêt de l'application. L'interface web est disponible sur `http://127.0.0.1:8000` et la documentation interactive de l'API sur `http://127.0.0.1:8000/docs`. À l'ouverture, l'interface exige une connexion ou la création d'un compte. Le navigateur ne reçoit jamais la clé Gemini : elle est conservée uniquement dans l'environnement du processus serveur. L'interface donne accès aux questions documentaires, à l'analyse photo, à l'historique, aux garages partenaires et au parcours d'approbation des ordres de travail.

4. **Données et modèles** : placer les fichiers de travail dans des chemins locaux configurés par `AUTODOC_HOME`, `INDEX_DIR`, `DB_PATH` et `FIGURES_DIR` (voir `src/config.py`). Garder les documents et données non publiques hors de Git.

5. **Secrets** : ajouter les clés nécessaires dans les secrets du Codespace ou les variables d'environnement, jamais dans le code, les prompts ou les journaux.

6. **Mettre à jour** : modifier et tester dans Codespaces, puis publier les changements avec `git push`. Un GPU n'est pas garanti dans Codespaces ; la recherche CLIP locale peut nécessiter des ressources adaptées.

### Test réel de Qwen dans Colab

Pour vérifier une vraie inférence (et pas seulement les tests unitaires avec modèle simulé), ouvrir [`notebooks/qwen_colab_smoke_test.ipynb`](notebooks/qwen_colab_smoke_test.ipynb) dans Google Colab et activer un runtime GPU. Le notebook teste la reconnaissance du symbole et de la couleur sur deux schémas synthétiques du corpus (moteur ambre et frein rouge). Il ne s'agit pas de photos réelles ni d'une validation de diagnostic mécanique.

## Configuration et secrets

Les secrets ne sont jamais enregistrés dans Git, les fichiers de configuration ou les journaux. `GEMINI_API_KEY` est demandée en saisie masquée dans le terminal à chaque démarrage de l'application et reste uniquement dans le processus serveur. Les autres secrets peuvent être fournis par les **secrets du Codespace** ou les variables d'environnement.

Option (non secrète) : `EXPERIMENTAL_PART_SUGGESTIONS` (`false` par défaut) active la suggestion de pièce et d'adresse.

| Secret | Usage |
|---|---|
| `HF_TOKEN` | Téléchargement de modèles si nécessaire |
| `GEMINI_API_KEY` | Demandée au lancement ; analyse d'image via le SDK Google GenAI |
| `APP_SECRET_KEY` | Signature des sessions API |
| `APPROVAL_HMAC_SECRET` | Signature des approbations d'ordres de travail |

Variable non secrète pour Gemini : `VLM_MODEL` (défaut `gemini-3.5-flash-lite`). Elle configure la génération de descriptions visuelles et de réponses RAG. Qwen2.5-VL reste disponible comme option locale ; l'application n'effectue aucun appel Gemini tant que `/chat` a trouvé des passages ou que l'endpoint de vision ou le script `scripts/check_vlm.py` n'est pas appelé.

## Corpus

Le corpus cible comprend 30 à 50 documents autorisés sur deux familles de véhicules : manuels, fiches « voyant » et « vérifications simples », documents d'entreprise et documents de test. Chaque document doit avoir une source, une licence et un groupe d'accès (`tous`, `gestionnaire`, `test`).

Un premier jeu de démonstration **entièrement fictif** est fourni dans `docs/synthetic_corpus/` : 8 fiches bilingues en Markdown et PDF, 4 schémas générés et 12 cas d'évaluation bilingues. Il ne contient aucun manuel constructeur, conseil de réparation détaillé, prix ou référence de pièce réelle. Les cas d'évaluation sont des données de test, pas des instructions à suivre. Les PDF peuvent être régénérés avec `python scripts/render_synthetic_corpus.py`.

Les PDF constructeurs ne sont **pas** republiés dans ce dépôt. Les documents réels du corpus restent à ajouter après vérification de leur autorisation et de leur licence.

Le registre des métadonnées suit les colonnes de `DocumentMeta` dans [`docs/corpus.csv`](docs/corpus.csv). Les valeurs multiples de `groupes_acces` sont séparées par des points-virgules. Pour vérifier le registre, exécuter `python scripts/validate_corpus.py`.

Les manuels, carnets, guides rapides et fiches du jeu de véhicules fictifs se génèrent avec `python scripts/generate_corpus_pdfs.py`. La source synthétique est `docs/autodoc_vehicles_data.json` ; dans cette copie du dépôt, elle reste à ajouter au suivi Git. Les PDF et leur manifeste sont écrits dans `data/corpus/`, ignoré par la règle `data/` de `.gitignore` : ils restent locaux et ne sont pas commités. Pour Colab, copier le dossier généré dans `MyDrive/autodoc/data/corpus/`.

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
- Client LLM Gemini pour les réponses structurées RAG ; l'endpoint image enchaîne description VLM, récupération filtrée et vérification des citations.
- Modules de recherche d'images CLIP et d'analyse d'image Qwen2.5-VL. Les tests utilisent des modèles simulés ; l'exécution réelle des modèles n'a pas été validée ici.
- Adaptateur VLM Gemini via Google GenAI SDK, endpoint d'image authentifié avec limites de taille, contrôle de format, normalisation et suppression de l'image temporaire.
- Application FastAPI avec authentification et contrôle d'accès par rôle.
- Graphe LangGraph et serveur MCP local : lecture de l'historique, des OT ouverts et des garages partenaires, ainsi que création simulée d'un OT. La création exige une approbation gestionnaire liée au contenu (HMAC) et une clé d'idempotence.
- Modules de reranking et de métriques d'évaluation de recherche.
- Jeu de démonstration fictif : 8 documents bilingues avec sources Markdown/PDF, 4 schémas et 12 cas d'évaluation (`docs/synthetic_corpus/`). Le registre `docs/corpus.csv` référence ce jeu ; `scripts/validate_corpus.py` le valide.
- Générateur du corpus véhicules (`scripts/generate_corpus_pdfs.py`) : les 32 PDF et `data/corpus/manifest.json` sont produits depuis la base synthétique. Les quatre manuels comptent de 12 à 14 pages et le manifeste inclut les pages des voyants.
- **Vérification ciblée du générateur :** 5 tests passent, couvrant l'ouverture PyMuPDF, les mentions de fiction, le contenu des manuels, le manifeste, les limites de pages et le rendu SVG. Trois PDF ont aussi été contrôlés visuellement.
- **Dernière vérification complète documentée :** 60 tests passaient et 1 échouait dans l'attendu nDCG (`tests/test_evaluation.py`), qui ne correspond pas au calcul de l'implémentation. La suite complète n'a pas été relancée avec les changements du générateur. Les tests ne valident pas encore les modèles réels ni un parcours complet déployé.

### À faire dans l’ensemble du projet

#### Corpus et ingestion

- Ajouter au suivi Git `docs/autodoc_vehicles_data.json`, actuellement non suivi dans cette copie du dépôt.
- Copier `data/corpus/` vers `MyDrive/autodoc/data/corpus/` et vérifier l'ingestion dans Colab.
- Ajouter les documents réels autorisés au corpus cible et documenter leurs sources, licences et groupes d'accès. Le corpus de véhicules actuel est synthétique et destiné au développement et à la démonstration.
- Valider de bout en bout l'ingestion, les métadonnées, le filtrage par groupes avant récupération et les citations vers les passages réellement récupérés.

#### Modèles et expérience produit

- Valider en conditions réelles le parcours photo → passages autorisés → réponse citée avec une clé fournie par l'environnement (aucun appel réel ne fait partie des tests unitaires).
- Tester CLIP et Qwen2.5-VL avec les vrais modèles dans un environnement disposant des ressources nécessaires.

#### Parcours d’intervention et sécurité

- Valider le parcours complet : photo, diagnostic sourcé, fiche de panne contextualisée, approbation, puis création simulée de l'ordre de travail.
- Vérifier sur ce parcours que toute création ou transmission exige un `approval_token` HMAC lié au contenu et à l'utilisateur, ainsi qu'une `idempotency_key`. Le générateur des 32 documents du corpus est fait ; il ne remplace pas la fiche de panne contextualisée produite par l'application.

#### Qualité et évaluation

- Vérifier la formule nDCG et corriger l'attendu de `tests/test_evaluation.py`, puis relancer toute la suite.
- Construire le jeu d'évaluation prévu (environ 150 scénarios), mesurer les résultats et adapter le reranker sur des données pertinentes.
- Compléter les tests d'accès, de citations, d'injection et de parcours de bout en bout ; publier les résultats observés sans les présenter comme des objectifs atteints.

#### Démonstration et livraison

- Finaliser la documentation et la démonstration dans Codespaces et Colab, y compris la copie des PDF vers Google Drive.
- Refaire une vérification complète du dépôt après les changements récents : la suite PDF ciblée passe (5 tests), mais la suite complète n'a pas été relancée.

### Jalons

- [x] **S1** Cadrage, corpus, architecture et analyse des risques
- [ ] **S2** Ingestion, recherche textuelle et visuelle, gestion des accès (V1) — ingestion, recherche textuelle avec filtre, CLIP et authentification par rôle sont implémentés ; un petit corpus fictif est prêt, les documents réels et la validation intégrée restent à compléter.
- [ ] **S3** VLM, citations et sorties structurées (V2) — endpoint Gemini et citations présents ; validation avec un vrai fournisseur et le parcours complet restent à faire.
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
